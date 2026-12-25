"""GitHub Search API 通道：Trending 页面解析失败时兜底，同时补充「新项目爆发榜」。"""

import time
from datetime import date, timedelta

from app.core.logging_config import get_logger
from app.domain.models.daily_digest import SourceStatus
from app.domain.registry.source_catalog import GITHUB_SEARCH_API_URL
from app.tools.http_client_tool import create_http_client

logger = get_logger(__name__)


def search_repositories(
    query: str,
    label: str,
    per_page: int = 20,
    sort: str = "stars",
) -> tuple[list[dict], SourceStatus]:
    started = time.perf_counter()
    params = {"q": query, "sort": sort, "order": "desc", "per_page": per_page}
    try:
        with create_http_client(with_github_auth=True) as client:
            response = client.get(GITHUB_SEARCH_API_URL, params=params)
            if response.status_code == 403:
                raise RuntimeError("GitHub API 限流（未配置 AI_PULSE_GITHUB_TOKEN）")
            response.raise_for_status()
            payload = response.json()
    except Exception as error:  # noqa: BLE001
        logger.warning("github search failed (%s): %s", label, error)
        return [], SourceStatus(
            source_name=label,
            source_kind="github",
            status="failed",
            latency_ms=int((time.perf_counter() - started) * 1000),
            message=str(error)[:200],
        )

    repositories = payload.get("items", []) or []
    return repositories, SourceStatus(
        source_name=label,
        source_kind="github",
        status="ok" if repositories else "empty",
        item_count=len(repositories),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


def build_recent_creation_query(topic: str, window_days: int, min_stars: int = 100) -> str:
    since = (date.today() - timedelta(days=window_days)).isoformat()
    return f"topic:{topic} created:>{since} stars:>{min_stars}"
