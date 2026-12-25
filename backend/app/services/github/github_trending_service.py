"""GitHub 榜单服务：组合官方 Trending 页面、Search API 兜底与 star 快照，产出日/周双榜。

口径说明（前端会原样展示）：
- 当天首次抓取后，结果按 (日期, 周期) 冻结，避免同日多次刷新造成排名跳变
- 涨星优先用「跨时间点的 star 快照差值」，冷启动时才退回 Trending 页面口径
"""

from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.enums.trending_period import TrendingPeriod
from app.domain.models.daily_digest import SourceStatus
from app.domain.models.github_repository import GithubRepository
from app.domain.registry.source_catalog import (
    GITHUB_HOT_SEARCH_TOPICS,
    GITHUB_HOT_SEARCH_WINDOW_DAYS,
)
from app.repositories.github_leaderboard_snapshot_repository import (
    load_frozen_leaderboard,
    save_frozen_leaderboard,
)
from app.repositories.github_star_snapshot_repository import prune_snapshots, record_snapshots
from app.services.github.github_star_growth_service import (
    apply_snapshot_growth,
    merge_repositories,
    rank_by_growth,
)
from app.tools.github_api_search_tool import build_recent_creation_query, search_repositories
from app.tools.github_trending_scraper_tool import fetch_trending

logger = get_logger(__name__)


def _repositories_from_search_payload(payload: list[dict], period: TrendingPeriod) -> list[GithubRepository]:
    repositories: list[GithubRepository] = []
    for item in payload:
        full_name = item.get("full_name") or ""
        if not full_name or "/" not in full_name:
            continue
        owner, repo_name = full_name.split("/", 1)
        repositories.append(
            GithubRepository(
                full_name=full_name,
                owner=owner,
                repo_name=repo_name,
                description=(item.get("description") or "")[:280],
                html_url=item.get("html_url") or f"https://github.com/{full_name}",
                language=item.get("language"),
                stars=int(item.get("stargazers_count") or 0),
                forks=int(item.get("forks_count") or 0),
                # 新建仓库的总星数即窗口期内的近似涨幅，明确标注为估算
                stars_gained=int(item.get("stargazers_count") or 0),
                growth_source="estimate",
                topics=list(item.get("topics") or [])[:6],
                period=period,
            )
        )
    return repositories


def collect_hot_new_projects(period: TrendingPeriod) -> tuple[list[GithubRepository], list[SourceStatus]]:
    """Search API 通道：抓最近新建且快速起量的仓库，补 Trending 页面覆盖不到的项目。"""
    window_days = GITHUB_HOT_SEARCH_WINDOW_DAYS[period]
    repositories: list[GithubRepository] = []
    statuses: list[SourceStatus] = []
    for topic in GITHUB_HOT_SEARCH_TOPICS[:2]:
        query = build_recent_creation_query(topic, window_days=window_days)
        payload, status = search_repositories(query, label=f"GitHub Search · topic:{topic}")
        statuses.append(status)
        repositories.extend(_repositories_from_search_payload(payload, period))
    return repositories, statuses


def build_leaderboard(
    period: TrendingPeriod, force_refresh: bool = False
) -> tuple[list[GithubRepository], list[SourceStatus]]:
    today = datetime.now(timezone.utc).astimezone().date()

    if not force_refresh:
        frozen = load_frozen_leaderboard(today, period)
        if frozen is not None:
            repositories, captured_at = frozen
            logger.info("github leaderboard (%s): reused frozen snapshot from %s", period, captured_at)
            return repositories, [
                SourceStatus(
                    source_name=f"GitHub {period.value} 榜单快照",
                    source_kind="github",
                    status="ok",
                    item_count=len(repositories),
                    message=f"复用 {captured_at.isoformat()} 冻结的当日榜单",
                )
            ]

    trending_repositories, trending_status = fetch_trending(period=period)
    statuses = [trending_status]

    hot_repositories: list[GithubRepository] = []
    if len(trending_repositories) < 10:
        hot_repositories, hot_statuses = collect_hot_new_projects(period)
        statuses.extend(hot_statuses)

    combined = merge_repositories(trending_repositories, hot_repositories)
    with_snapshot_growth = apply_snapshot_growth(combined, period)
    captured_at = datetime.now(timezone.utc)
    leaderboard = rank_by_growth(with_snapshot_growth, limit=20, captured_at=captured_at)

    record_snapshots(with_snapshot_growth, captured_at)
    save_frozen_leaderboard(today, period, leaderboard, captured_at)
    logger.info("github leaderboard (%s): %d repos captured at %s", period, len(leaderboard), captured_at)
    return leaderboard, statuses


def collect_github_leaderboards(
    force_refresh: bool = False,
) -> tuple[list[GithubRepository], list[GithubRepository], list[SourceStatus]]:
    daily, daily_statuses = build_leaderboard(TrendingPeriod.DAILY, force_refresh=force_refresh)
    weekly, weekly_statuses = build_leaderboard(TrendingPeriod.WEEKLY, force_refresh=force_refresh)
    return daily, weekly, daily_statuses + weekly_statuses


def cleanup_old_snapshots(retention_days: int) -> int:
    return prune_snapshots(retention_days)
