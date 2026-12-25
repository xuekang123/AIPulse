"""Google News 检索通道：用来补齐官方 RSS 覆盖不到的访谈、播客与二手报道。"""

from urllib.parse import quote_plus

from app.core.logging_config import get_logger
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import SourceStatus
from app.domain.registry.source_catalog import GOOGLE_NEWS_RSS_SEARCH_URL
from app.tools.raw_news_item import RawNewsItem
from app.tools.rss_feed_reader_tool import fetch_feed_items_with_kind

logger = get_logger(__name__)


def build_google_news_rss_url(query: str, language: str = "en") -> str:
    if language == "zh":
        return f"{GOOGLE_NEWS_RSS_SEARCH_URL}?q={quote_plus(query)}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    return f"{GOOGLE_NEWS_RSS_SEARCH_URL}?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"


def search_news(
    query: str,
    label: str,
    company_key: str,
    source_kind: SourceKind = SourceKind.NEWS_MEDIA,
    language: str = "en",
    max_items: int = 6,
    priority: int = 70,
) -> tuple[list[RawNewsItem], SourceStatus]:
    url = build_google_news_rss_url(query, language=language)
    items, status = fetch_feed_items_with_kind(
        source_name=label,
        feed_url=url,
        source_kind=source_kind,
        language=language,
        priority=priority,
        max_items=max_items,
    )
    for item in items:
        item.company_hint = company_key
        # Google News 的标题带 " - 媒体名" 后缀，去掉以保持列表整齐
        if " - " in item.title:
            item.title = item.title.rsplit(" - ", 1)[0].strip()
    return items, status


def search_interviews(company_key: str, query: str, max_items: int = 5) -> tuple[list[RawNewsItem], SourceStatus]:
    return search_news(
        query=query,
        label="Google News · 人物访谈",
        company_key=company_key,
        source_kind=SourceKind.INTERVIEW,
        max_items=max_items,
        priority=88,
    )
