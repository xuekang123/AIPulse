"""公司档案 → 采集任务：让 ai_company_catalog 里的 official_feeds / news_query 真正驱动抓取。

验收清单 D-15 指出这两个字段此前是死字段。这里把它们转成两类任务：
1. 官方订阅：档案里登记且实测可达的 RSS，直接变成官方一手通道
2. 定向检索：档案里的 news_query 没有稳定 RSS 可用时，走 Hacker News 检索补位
"""

from dataclasses import replace

from app.core.logging_config import get_logger
from app.domain.enums.ai_company import AiCompany
from app.domain.enums.source_kind import SourceKind
from app.domain.registry.ai_company_catalog import COMPANY_PROFILES
from app.domain.registry.source_catalog import (
    COMPANY_HN_QUERIES,
    OFFICIAL_FEED_SOURCES,
    TOPIC_HN_QUERIES,
    NewsFeedSource,
)
from app.tools.hacker_news_search_tool import search_stories

logger = get_logger(__name__)

# 档案里登记过、但实测不可达的官方 feed（中国大陆网络下超时 / 连接重置 / 已下线）。
# 保留在目录里是为了「换网络后可一键重启」，默认不参与抓取。
UNREACHABLE_OFFICIAL_FEEDS: dict[str, str] = {
    "https://ai.meta.com/blog/rss/": "连接重置（Meta 自建站）",
    "https://blogs.microsoft.com/ai/feed/": "HTTP 410，站点已下线",
    "https://blogs.nvidia.com/feed/": "连接重置（NVIDIA 自建站）",
    "https://blog.google/technology/ai/rss/": "读取超时（Google 自建站）",
    "https://www.anthropic.com/rss.xml": "HTTP 404，Anthropic 不提供 RSS",
    "https://mistral.ai/feed.xml": "读取超时",
}


def derive_official_sources() -> list[NewsFeedSource]:
    """从公司档案派生官方一手通道：跳过不可达地址与已内置的重复源。"""
    existing_urls = {feed.feed_url for feed in OFFICIAL_FEED_SOURCES}
    derived: list[NewsFeedSource] = []
    for profile in COMPANY_PROFILES:
        for feed_url in profile.official_feeds:
            if feed_url in existing_urls or feed_url in UNREACHABLE_OFFICIAL_FEEDS:
                continue
            existing_urls.add(feed_url)
            derived.append(
                NewsFeedSource(
                    source_name=f"{profile.display_name} 官方",
                    feed_url=feed_url,
                    source_kind=SourceKind.OFFICIAL_BLOG,
                    language="zh" if profile.region == "china" else "en",
                    default_company=profile.key,
                    priority=86,
                    lookback_hours=168,
                )
            )
    if derived:
        logger.info("derived %d official feeds from company profiles", len(derived))
    return derived


def derive_company_search_tasks(max_items: int = 4):
    """档案里没有可用 RSS 的公司，用 Hacker News 定向检索补位（返回可并行执行的任务）。

    除公司名外再追加 4 条议题检索：资本 / 算力 / 开源 / 监管这四类新闻来源分散，
    只按公司名搜会长期为空。
    """
    from functools import partial

    company_tasks = [
        partial(search_stories, query, company_key, label=f"Hacker News · {query}", max_items=max_items)
        for query, company_key in COMPANY_HN_QUERIES
    ]
    topic_tasks = [
        partial(search_stories, query, AiCompany.OTHER, label=f"Hacker News · {query}", max_items=max_items)
        for query in TOPIC_HN_QUERIES
    ]
    return company_tasks + topic_tasks


def official_sources_with_derived() -> tuple[NewsFeedSource, ...]:
    return tuple(OFFICIAL_FEED_SOURCES) + tuple(derive_official_sources())


def with_company(feed: NewsFeedSource, company_key: str) -> NewsFeedSource:
    return replace(feed, default_company=company_key)
