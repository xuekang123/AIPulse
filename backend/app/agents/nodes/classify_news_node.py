"""节点：把原始条目转成结构化新闻（公司 / 分类 / 重要度 / 摘要），写入 SQLite 并补齐时间窗。

三道处理：
1. AI 相关性与质量闸门（见 news_classifier_service）
2. 新鲜度窗口：新闻 24h、官方博客 48h（官方博客不是日更，24h 常常一条没有）、访谈 168h
3. 与已入库条目合并：单次抓取抖动时，用近端缓存补齐当日窗口，避免日报条数忽高忽低
"""

from datetime import datetime, timezone

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.repositories.news_article_repository import list_articles, upsert_articles
from app.services.news.news_classifier_service import (
    build_news_article,
    detect_company_key,
    is_ai_related,
)
from app.services.news.news_summary_service import summarize_articles

logger = get_logger(__name__)

MAX_ARTICLES_PER_RUN = 200


def _window_hours(source_kind: SourceKind, windows: dict[SourceKind, int], fallback: int) -> int:
    return windows.get(source_kind, fallback)


def _load_cached_within_window(windows: dict[SourceKind, int], fallback: int) -> list[NewsArticle]:
    """取近端已入库条目，再按各自窗口过滤（新闻 / 官方 / 访谈窗口不同）。"""
    widest = max([*windows.values(), fallback])
    now = datetime.now(timezone.utc)
    merged: dict[str, NewsArticle] = {}
    for article in list_articles(lookback_hours=widest, limit=300):
        age_hours = (now - article.published_at).total_seconds() / 3600
        if age_hours > _window_hours(article.source_kind, windows, fallback):
            continue
        merged.setdefault(article.url.split("?")[0].lower(), article)
    return list(merged.values())


def classify_news_node(state: DailyDigestState) -> dict:
    settings = get_settings()
    news_window = settings.news_lookback_hours
    interview_window = settings.interview_lookback_hours
    official_window = settings.official_lookback_hours
    windows = {
        SourceKind.INTERVIEW: interview_window,
        SourceKind.OFFICIAL_BLOG: official_window,
    }
    now = datetime.now(timezone.utc)

    raw_items = state.get("raw_news_items", [])
    seen_urls: set[str] = set()
    fresh_articles: list[NewsArticle] = []
    filtered_out = 0
    expired = 0

    for item in raw_items:
        url_key = item.url.split("?")[0].lower()
        if url_key in seen_urls:
            continue
        seen_urls.add(url_key)

        company_key = detect_company_key(item.title, item.summary, item.company_hint)
        if not is_ai_related(item, company_key):
            filtered_out += 1
            continue

        age_hours = max(0.0, (now - item.published_at).total_seconds() / 3600)
        if age_hours > _window_hours(item.source_kind, windows, news_window):
            expired += 1
            continue

        fresh_articles.append(build_news_article(item, company_key))

    # 与近端已入库条目合并：网络抖动导致某次只抓到 4 条官方源时，日报不至于从 10 条掉到 4 条
    merged: dict[str, NewsArticle] = {}
    for article in _load_cached_within_window(windows, news_window):
        merged[article.url.split("?")[0].lower()] = article
    fresh_keys = {article.url.split("?")[0].lower() for article in fresh_articles}
    cached_only = sum(1 for key in merged if key not in fresh_keys)
    for article in fresh_articles:
        merged[article.url.split("?")[0].lower()] = article

    articles = sorted(merged.values(), key=lambda item: (item.importance_score, item.published_at), reverse=True)
    articles = articles[:MAX_ARTICLES_PER_RUN]

    summary_result = summarize_articles(articles)
    upsert_result = upsert_articles(articles)

    # 把对象 id 对齐到数据库真实 id：本轮新抓的条目带着新 uuid，但同 URL 的旧行会被保留，
    # 不对齐的话日报快照存下的是一批「库里不存在」的 id，详情页就会 404。
    reconciled = 0
    for article in articles:
        canonical_id = upsert_result.id_by_url.get(article.url)
        if canonical_id and canonical_id != article.id:
            article.id = canonical_id
            reconciled += 1

    interview_count = sum(1 for article in articles if article.source_kind == SourceKind.INTERVIEW)
    summary_label = "模型摘要" if summary_result.mode == "llm" else "原文摘录（未启用模型）"
    trace = (
        f"分类与打分：{len(articles)} 条入库（访谈 {interview_count} 条），"
        f"新增 {upsert_result.inserted} 条 / 更新 {upsert_result.updated} 条，"
        f"复用近端缓存补齐 {cached_only} 条，过滤非 AI 内容 {filtered_out} 条、超窗 {expired} 条，"
        f"对齐既有 id {reconciled} 条，摘要方式：{summary_label}"
    )
    logger.info(
        "classified %d articles (inserted=%d, updated=%d, cached_only=%d, filtered=%d, expired=%d, summary=%s)",
        len(articles),
        upsert_result.inserted,
        upsert_result.updated,
        cached_only,
        filtered_out,
        expired,
        summary_result.mode,
    )
    return {
        "news_articles": articles,
        "agent_trace": [trace],
        "summary_mode": summary_result.mode,
        "summary_llm_count": summary_result.llm_count,
    }
