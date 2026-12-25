"""LangGraph 主编排图：采集 → 分类 → 榜单 → 成稿。改流程只需改这里的节点与边。

START → 官方源 → 媒体源 → 访谈源 → 公司定向检索 → 分类打分 ─┬─(有新闻)→ GitHub 榜单 → 成稿 → END
                                                          └─(全空) → 复用缓存快照 → GitHub 榜单 → 成稿 → END
"""

import uuid
from datetime import datetime, timezone

from langgraph.graph import END, START, StateGraph

from app.agents.nodes.classify_news_node import classify_news_node
from app.agents.nodes.compose_daily_digest_node import compose_daily_digest_node
from app.agents.nodes.fetch_community_news_node import fetch_community_news_node
from app.agents.nodes.fetch_github_leaderboards_node import fetch_github_leaderboards_node
from app.agents.nodes.fetch_interview_news_node import fetch_interview_news_node
from app.agents.nodes.fetch_media_news_node import fetch_media_news_node
from app.agents.nodes.fetch_official_news_node import fetch_official_news_node
from app.agents.nodes.load_cached_news_node import load_cached_news_node
from app.agents.state.daily_digest_state import DailyDigestState, empty_state
from app.core.logging_config import get_logger
from app.domain.models.daily_digest import DailyDigest
from app.repositories.sqlite_database import initialize_database

logger = get_logger(__name__)

NODE_FETCH_OFFICIAL_NEWS = "fetch_official_news"
NODE_FETCH_MEDIA_NEWS = "fetch_media_news"
NODE_FETCH_INTERVIEW_NEWS = "fetch_interview_news"
NODE_FETCH_COMMUNITY_NEWS = "fetch_community_news"
NODE_CLASSIFY_NEWS = "classify_news"
NODE_LOAD_CACHED_NEWS = "load_cached_news"
NODE_FETCH_GITHUB_LEADERBOARDS = "fetch_github_leaderboards"
NODE_COMPOSE_DIGEST = "compose_daily_digest"


def _route_after_classification(state: DailyDigestState) -> str:
    if state.get("news_articles"):
        return NODE_FETCH_GITHUB_LEADERBOARDS
    return NODE_LOAD_CACHED_NEWS


def build_daily_digest_graph():
    graph = StateGraph(DailyDigestState)
    graph.add_node(NODE_FETCH_OFFICIAL_NEWS, fetch_official_news_node)
    graph.add_node(NODE_FETCH_MEDIA_NEWS, fetch_media_news_node)
    graph.add_node(NODE_FETCH_INTERVIEW_NEWS, fetch_interview_news_node)
    graph.add_node(NODE_FETCH_COMMUNITY_NEWS, fetch_community_news_node)
    graph.add_node(NODE_CLASSIFY_NEWS, classify_news_node)
    graph.add_node(NODE_LOAD_CACHED_NEWS, load_cached_news_node)
    graph.add_node(NODE_FETCH_GITHUB_LEADERBOARDS, fetch_github_leaderboards_node)
    graph.add_node(NODE_COMPOSE_DIGEST, compose_daily_digest_node)

    graph.add_edge(START, NODE_FETCH_OFFICIAL_NEWS)
    graph.add_edge(NODE_FETCH_OFFICIAL_NEWS, NODE_FETCH_MEDIA_NEWS)
    graph.add_edge(NODE_FETCH_MEDIA_NEWS, NODE_FETCH_INTERVIEW_NEWS)
    graph.add_edge(NODE_FETCH_INTERVIEW_NEWS, NODE_FETCH_COMMUNITY_NEWS)
    graph.add_edge(NODE_FETCH_COMMUNITY_NEWS, NODE_CLASSIFY_NEWS)
    graph.add_conditional_edges(
        NODE_CLASSIFY_NEWS,
        _route_after_classification,
        {
            NODE_FETCH_GITHUB_LEADERBOARDS: NODE_FETCH_GITHUB_LEADERBOARDS,
            NODE_LOAD_CACHED_NEWS: NODE_LOAD_CACHED_NEWS,
        },
    )
    graph.add_edge(NODE_LOAD_CACHED_NEWS, NODE_FETCH_GITHUB_LEADERBOARDS)
    graph.add_edge(NODE_FETCH_GITHUB_LEADERBOARDS, NODE_COMPOSE_DIGEST)
    graph.add_edge(NODE_COMPOSE_DIGEST, END)
    return graph.compile()


DAILY_DIGEST_GRAPH = build_daily_digest_graph()


def run_daily_digest_pipeline(run_id: str | None = None, force_github_refresh: bool = False) -> DailyDigest:
    """同步跑完整条流水线；调用方负责放到线程 / 后台任务里避免阻塞请求。"""
    run_id = run_id or uuid.uuid4().hex
    initialize_database()
    started = datetime.now(timezone.utc)
    logger.info("digest pipeline started (run_id=%s, force_github=%s)", run_id, force_github_refresh)
    state = empty_state(run_id)
    state["force_github_refresh"] = force_github_refresh
    final_state = DAILY_DIGEST_GRAPH.invoke(state)
    digest = final_state.get("digest")
    if digest is None:
        raise RuntimeError("流水线结束但没有产出日报，请检查节点日志")
    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
    logger.info("digest pipeline finished in %.1fs", elapsed)
    return digest
