"""Hacker News 检索通道（Algolia relevance 检索）：抓技术社区里关于各实验室访谈、爆料的第一现场。"""

import time
from datetime import datetime, timedelta, timezone

from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import SourceStatus
from app.domain.registry.source_catalog import HACKER_NEWS_ALGOLIA_SEARCH_URL
from app.tools.http_client_tool import describe_network_error, get_with_egress_fallback
from app.tools.raw_news_item import RawNewsItem

logger = get_logger(__name__)


def search_stories(
    query: str,
    company_key: str,
    label: str = "Hacker News",
    min_points: int | None = None,
    max_items: int = 6,
    lookback_days: int = 30,
) -> tuple[list[RawNewsItem], SourceStatus]:
    started = time.perf_counter()
    if min_points is None:
        min_points = get_settings().hn_min_points
    threshold = int((datetime.now(timezone.utc) - timedelta(days=lookback_days)).timestamp())
    params = {
        "query": query,
        "tags": "story",
        "hitsPerPage": max(max_items * 3, 12),
        "numericFilters": f"points>{min_points},created_at_i>{threshold}",
    }
    try:
        response = get_with_egress_fallback(HACKER_NEWS_ALGOLIA_SEARCH_URL, params=params)
        payload = response.json()
    except Exception as error:  # noqa: BLE001
        reason = describe_network_error(HACKER_NEWS_ALGOLIA_SEARCH_URL, error)
        logger.warning("hacker news failed (%s): %s", query, reason)
        return [], SourceStatus(
            source_name=label,
            source_kind=SourceKind.COMMUNITY,
            status="failed",
            latency_ms=int((time.perf_counter() - started) * 1000),
            message=reason[:200],
        )

    items: list[RawNewsItem] = []
    for hit in payload.get("hits", []):
        title = (hit.get("title") or "").strip()
        points = int(hit.get("points") or 0)
        url = hit.get("url") or ""
        # 只收有外链的真实报道：纯 HN 讨论帖既没有信息量，也无法追溯原文
        if not title or points < min_points or not url.startswith("http"):
            continue
        created_at = hit.get("created_at_i")
        published_at = (
            datetime.fromtimestamp(created_at, tz=timezone.utc) if created_at else datetime.now(timezone.utc)
        )
        items.append(
            RawNewsItem(
                title=title,
                url=url,
                summary=(
                    f"Hacker News 热门讨论：{points} points / {hit.get('num_comments', 0)} 条评论，"
                    f"检索词「{query}」"
                ),
                published_at=published_at,
                source_name=f"Hacker News · {query}",
                source_kind=SourceKind.COMMUNITY,
                company_hint=company_key,
                language="en",
                priority=70,
                tags=["Hacker News"],
            )
        )
        if len(items) >= max_items:
            break

    return items, SourceStatus(
        source_name=f"Hacker News · {query}",
        source_kind=SourceKind.COMMUNITY,
        status="ok" if items else "empty",
        item_count=len(items),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
