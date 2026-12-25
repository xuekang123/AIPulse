"""LangGraph 共享状态：每个节点只往回写自己负责的字段，用 operator.add 累加轨迹与采集状态。"""

import operator
from typing import Annotated, TypedDict

from app.domain.models.daily_digest import DailyDigest, SourceStatus
from app.domain.models.github_repository import GithubRepository
from app.domain.models.news_article import NewsArticle
from app.tools.raw_news_item import RawNewsItem


class DailyDigestState(TypedDict, total=False):
    run_id: str
    raw_news_items: Annotated[list[RawNewsItem], operator.add]
    news_articles: list[NewsArticle]
    github_daily: list[GithubRepository]
    github_weekly: list[GithubRepository]
    source_statuses: Annotated[list[SourceStatus], operator.add]
    agent_trace: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    # 摘要模式：llm（模型生成）| excerpt（原文摘录，未启用模型）
    summary_mode: str
    summary_llm_count: int
    # true 时忽略当日冻结的 GitHub 榜单，重新抓取
    force_github_refresh: bool
    digest: DailyDigest | None


def empty_state(run_id: str) -> DailyDigestState:
    return {
        "run_id": run_id,
        "raw_news_items": [],
        "news_articles": [],
        "github_daily": [],
        "github_weekly": [],
        "source_statuses": [],
        "agent_trace": [],
        "errors": [],
        "digest": None,
    }
