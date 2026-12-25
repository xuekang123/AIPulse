"""新闻采集编排：官方 / 媒体 / 访谈 / 社区 四通道并行抓取，最后统一去重。

新增一个通道只需写一个返回 (items, status) 的函数，再挂到 collect_all_news 上。
公司档案里登记的官方订阅由 company_watch_service 派生，避免目录与实际抓取脱节。
"""

from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Callable

from app.core.logging_config import get_logger
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import SourceStatus
from app.domain.registry.source_catalog import (
    GOOGLE_NEWS_COMPANY_QUERIES,
    GOOGLE_NEWS_INTERVIEW_QUERIES,
    INTERVIEW_FEED_SOURCES,
    INTERVIEW_HN_QUERIES,
    MEDIA_FEED_SOURCES,
)
from app.services.news.company_watch_service import (
    derive_company_search_tasks,
    official_sources_with_derived,
)
from app.tools.anthropic_news_scraper_tool import fetch_anthropic_news
from app.tools.google_news_probe_tool import is_google_news_enabled
from app.tools.google_news_search_tool import search_news
from app.tools.hacker_news_search_tool import search_stories
from app.tools.raw_news_item import RawNewsItem
from app.tools.rss_feed_reader_tool import fetch_feed_items

logger = get_logger(__name__)

FetchResult = tuple[list[RawNewsItem], SourceStatus]
FetchTask = Callable[[], FetchResult]


def run_in_parallel(tasks: list[FetchTask], max_workers: int = 10) -> list[FetchResult]:
    if not tasks:
        return []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(lambda task: task(), tasks))


def collect_official_news(max_items_per_feed: int = 8) -> FetchResult:
    """官方一手：内置清单 + 公司档案派生的订阅（同一 URL 只抓一次）。"""
    tasks: list[FetchTask] = [
        partial(fetch_feed_items, feed, max_items=max_items_per_feed)
        for feed in official_sources_with_derived()
    ]
    tasks.append(partial(fetch_anthropic_news, max_items=max_items_per_feed))
    return _merge(run_in_parallel(tasks))


def collect_media_news(max_items_per_feed: int = 12) -> FetchResult:
    tasks = [partial(fetch_feed_items, feed, max_items=max_items_per_feed) for feed in MEDIA_FEED_SOURCES]
    return _merge(run_in_parallel(tasks))


def collect_interview_news(max_items_per_feed: int = 6) -> FetchResult:
    """访谈通道：播客 RSS（员工 / 创始人 / 投资人）+ Hacker News 人名检索（+ 可选 Google News）。"""
    tasks: list[FetchTask] = [
        partial(fetch_feed_items, feed, max_items=max_items_per_feed) for feed in INTERVIEW_FEED_SOURCES
    ]
    tasks.extend(
        partial(search_stories, query, company_key, label=f"Hacker News · {query}", max_items=3)
        for query, company_key in INTERVIEW_HN_QUERIES
    )
    if is_google_news_enabled():
        tasks.extend(
            partial(
                search_news,
                query=query,
                label="Google News · 人物访谈",
                company_key=company_key,
                source_kind=SourceKind.INTERVIEW,
                max_items=4,
                priority=88,
            )
            for query, company_key in GOOGLE_NEWS_INTERVIEW_QUERIES
        )
    return _merge(run_in_parallel(tasks))


def collect_community_news(max_items_per_source: int = 4) -> FetchResult:
    """社区通道：按公司做定向检索，补官方 RSS 不可达的大厂（Google / NVIDIA / xAI / Microsoft 等）。"""
    tasks: list[FetchTask] = derive_company_search_tasks(max_items=max_items_per_source)
    if is_google_news_enabled():
        tasks.extend(
            partial(
                search_news,
                query=query,
                label="Google News · 公司动态",
                company_key=company_key,
                source_kind=SourceKind.NEWS_MEDIA,
                max_items=6,
                priority=86,
            )
            for query, company_key in GOOGLE_NEWS_COMPANY_QUERIES
        )
    return _merge(run_in_parallel(tasks, max_workers=12))


def collect_all_news() -> FetchResult:
    official = collect_official_news()
    media = collect_media_news()
    interviews = collect_interview_news()
    community = collect_community_news()
    items = _dedupe(official[0] + media[0] + interviews[0] + community[0])
    statuses = official[1] + media[1] + interviews[1] + community[1]
    logger.info(
        "news collected: %d unique items (official=%d, media=%d, interview=%d, community=%d)",
        len(items),
        len(official[0]),
        len(media[0]),
        len(interviews[0]),
        len(community[0]),
    )
    return items, statuses


def _merge(results: list[FetchResult]) -> FetchResult:
    items: list[RawNewsItem] = []
    statuses: list[SourceStatus] = []
    for batch_items, status in results:
        items.extend(batch_items)
        statuses.append(status)
    return _dedupe(items), statuses


def _dedupe(items: list[RawNewsItem]) -> list[RawNewsItem]:
    """按 URL 与标题双重去重：同一篇内容常被多个渠道重复收录。"""
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[RawNewsItem] = []
    for item in items:
        url_key = item.url.split("?")[0].lower()
        title_key = "".join(item.title.lower().split())[:60]
        if url_key in seen_urls or title_key in seen_titles:
            continue
        seen_urls.add(url_key)
        seen_titles.add(title_key)
        unique.append(item)
    return unique
