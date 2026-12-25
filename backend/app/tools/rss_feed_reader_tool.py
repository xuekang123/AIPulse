"""RSS / Atom 通用读取器：把任意订阅源解析成 RawNewsItem 列表，并隔离单个源的失败。"""

import html
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser

from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import SourceStatus
from app.domain.registry.source_catalog import NewsFeedSource
from app.tools.http_client_tool import describe_network_error, get_with_egress_fallback
from app.tools.raw_news_item import RawNewsItem

logger = get_logger(__name__)

_TAG_PATTERN = re.compile(r"<[^>]+>")
_WHITESPACE_PATTERN = re.compile(r"\s+")


def strip_html(text: str) -> str:
    return _WHITESPACE_PATTERN.sub(" ", _TAG_PATTERN.sub(" ", html.unescape(text or ""))).strip()


def _parse_published(entry, fallback: datetime) -> datetime:
    for attribute in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attribute, None)
        if parsed:
            return datetime(*parsed[:6], tzinfo=timezone.utc)
    for attribute in ("published", "updated"):
        raw = getattr(entry, attribute, None)
        if raw:
            try:
                return parsedate_to_datetime(raw).astimezone(timezone.utc)
            except (TypeError, ValueError):
                continue
    return fallback


def _entry_outlet(entry) -> str:
    """Google News 条目的 <source> 是原始媒体名；取不到就返回空串。"""
    source = getattr(entry, "source", None)
    if isinstance(source, dict):
        return strip_html(str(source.get("title") or ""))[:40]
    return ""


def fetch_feed_items(
    feed: NewsFeedSource,
    max_items: int | None = None,
    lookback_hours: int | None = None,
) -> tuple[list[RawNewsItem], SourceStatus]:
    settings = get_settings()
    max_items = max_items or settings.news_max_items_per_feed
    lookback = feed.lookback_hours or lookback_hours or settings.news_lookback_hours
    started = time.perf_counter()

    try:
        response = get_with_egress_fallback(feed.feed_url)
        parsed = feedparser.parse(response.content)
    except Exception as error:  # noqa: BLE001 - 任何网络/解析问题都只降级该源
        reason = describe_network_error(feed.feed_url, error)
        logger.warning("feed failed: %s (%s)", feed.source_name, reason)
        return [], SourceStatus(
            source_name=feed.source_name,
            source_kind=feed.source_kind,
            status="failed",
            latency_ms=int((time.perf_counter() - started) * 1000),
            message=reason[:200],
        )

    now = datetime.now(timezone.utc)
    threshold = now - timedelta(hours=lookback)
    items: list[RawNewsItem] = []
    for entry in parsed.entries[: max_items * 3]:
        title = strip_html(getattr(entry, "title", ""))
        link = getattr(entry, "link", "")
        if not title or not link:
            continue
        published_at = _parse_published(entry, now)
        # 少数源（如 InfoQ）时间戳超前，直接钳到当前时间，避免出现「未来新闻」
        if published_at > now + timedelta(hours=1):
            published_at = now
        if published_at < threshold:
            continue
        summary = strip_html(getattr(entry, "summary", "") or getattr(entry, "description", ""))
        items.append(
            RawNewsItem(
                title=title,
                url=link,
                summary=summary[:600],
                published_at=published_at,
                # Google News 只是聚合器：条目自带真实媒体名，直接用它，
                # 否则列表里全都显示「Google News · 公司动态」，看不出是哪家媒体在报
                source_name=_entry_outlet(entry) or feed.source_name,
                source_kind=feed.source_kind,
                company_hint=feed.default_company,
                language=feed.language,
                priority=feed.priority,
                tags=[feed.source_name],
            )
        )
        if len(items) >= max_items:
            break

    status = SourceStatus(
        source_name=feed.source_name,
        source_kind=feed.source_kind,
        status="ok" if items else "empty",
        item_count=len(items),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
    return items, status


def fetch_feed_items_with_kind(
    source_name: str,
    feed_url: str,
    source_kind: SourceKind,
    language: str = "en",
    priority: int = 65,
    max_items: int = 6,
) -> tuple[list[RawNewsItem], SourceStatus]:
    """给动态来源（如 Google News 检索结果）用的便捷入口。"""
    return fetch_feed_items(
        NewsFeedSource(
            source_name=source_name,
            feed_url=feed_url,
            source_kind=source_kind,
            language=language,
            priority=priority,
        ),
        max_items=max_items,
    )
