"""Anthropic 官方新闻页解析：Anthropic 没有可用 RSS，只能从 /news 列表页抓卡片。

卡片结构：<article> 内 <time>日期</time> + <a href="/news/slug"> 包住的 <h3>标题</h3> 与摘要。
页面改版时只改本文件；失败由上层降级为「该源不可用」。
"""

import re
import time
from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.enums.ai_company import AiCompany
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import SourceStatus
from app.domain.registry.source_catalog import ANTHROPIC_NEWS_PAGE_URL
from app.tools.http_client_tool import describe_network_error, get_with_egress_fallback
from app.tools.raw_news_item import RawNewsItem
from app.tools.rss_feed_reader_tool import strip_html

logger = get_logger(__name__)

_ARTICLE_SPLIT_PATTERN = re.compile(r"<article")
_ARTICLE_LINK_PATTERN = re.compile(r'href="(/(?:news|research)/[^"#?]+)"')
_TITLE_PATTERN = re.compile(r"<h3[^>]*>([\s\S]*?)</h3>")
_SUMMARY_PATTERN = re.compile(r'data-component="Body"[^>]*>([\s\S]*?)</p>')
_DATE_PATTERN = re.compile(r"<time[^>]*>([^<]+)</time>")
_SUMMARY_LIMIT = 260


def _parse_date(raw: str, fallback: datetime) -> datetime:
    for fmt in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return fallback


def fetch_anthropic_news(max_items: int = 6, lookback_hours: int = 168) -> tuple[list[RawNewsItem], SourceStatus]:
    started = time.perf_counter()
    try:
        response = get_with_egress_fallback(ANTHROPIC_NEWS_PAGE_URL)
        page = response.text
    except Exception as error:  # noqa: BLE001
        reason = describe_network_error(ANTHROPIC_NEWS_PAGE_URL, error)
        logger.warning("anthropic news page failed: %s", reason)
        return [], SourceStatus(
            source_name="Anthropic 官方",
            source_kind=SourceKind.OFFICIAL_BLOG,
            status="failed",
            latency_ms=int((time.perf_counter() - started) * 1000),
            message=reason[:200],
        )

    now = datetime.now(timezone.utc)
    items: list[RawNewsItem] = []
    seen_slugs: set[str] = set()
    for block in _ARTICLE_SPLIT_PATTERN.split(page)[1:]:
        link_match = _ARTICLE_LINK_PATTERN.search(block)
        title_match = _TITLE_PATTERN.search(block)
        if not link_match or not title_match:
            continue
        slug = link_match.group(1)
        if slug in seen_slugs:
            continue
        seen_slugs.add(slug)
        title = strip_html(title_match.group(1))
        if not title:
            continue
        date_match = _DATE_PATTERN.search(block)
        published_at = _parse_date(date_match.group(1), now) if date_match else now
        if (now - published_at).total_seconds() > lookback_hours * 3600:
            continue
        summary_match = _SUMMARY_PATTERN.search(block)
        items.append(
            RawNewsItem(
                title=title,
                url=f"https://www.anthropic.com{slug}",
                summary=(strip_html(summary_match.group(1)) if summary_match else "")[:_SUMMARY_LIMIT],
                published_at=published_at,
                source_name="Anthropic 官方",
                source_kind=SourceKind.OFFICIAL_BLOG,
                company_hint=AiCompany.ANTHROPIC,
                language="en",
                priority=93,
                tags=["Anthropic 官方"],
            )
        )
        if len(items) >= max_items:
            break

    return items, SourceStatus(
        source_name="Anthropic 官方",
        source_kind=SourceKind.OFFICIAL_BLOG,
        status="ok" if items else "empty",
        item_count=len(items),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
