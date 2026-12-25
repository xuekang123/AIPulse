"""涨星计算：用同一仓库跨时间点的 star 快照算出真实增量，而不是只信页面上的约数。"""

from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.enums.trending_period import TrendingPeriod
from app.domain.models.github_repository import GithubRepository
from app.repositories.github_star_snapshot_repository import load_baseline_stars

logger = get_logger(__name__)

PERIOD_TO_HOURS: dict[TrendingPeriod, int] = {
    TrendingPeriod.DAILY: 24,
    TrendingPeriod.WEEKLY: 168,
}


def apply_snapshot_growth(
    repositories: list[GithubRepository],
    period: TrendingPeriod,
) -> list[GithubRepository]:
    if not repositories:
        return []
    period_hours = PERIOD_TO_HOURS[period]
    baselines = load_baseline_stars([repo.full_name for repo in repositories], period_hours)
    enriched: list[GithubRepository] = []
    for repo in repositories:
        baseline = baselines.get(repo.full_name)
        if baseline is not None and repo.stars >= baseline:
            enriched.append(
                repo.model_copy(
                    update={
                        "stars_gained": repo.stars - baseline,
                        "growth_source": "snapshot",
                    }
                )
            )
        else:
            enriched.append(repo)
    return enriched


def rank_by_growth(
    repositories: list[GithubRepository],
    limit: int = 20,
    captured_at: datetime | None = None,
) -> list[GithubRepository]:
    ordered = sorted(
        repositories,
        key=lambda repo: (repo.stars_gained, repo.stars),
        reverse=True,
    )[:limit]
    # 用真实抓取时间戳，而不是序列化时刻，前端展示的「榜单快照时间」才可信
    stamped_at = captured_at or datetime.now(timezone.utc)
    return [
        repo.model_copy(update={"rank": index, "captured_at": stamped_at})
        for index, repo in enumerate(ordered, start=1)
    ]


def merge_repositories(*groups: list[GithubRepository]) -> list[GithubRepository]:
    """同仓库可能同时出现在 Trending 与 Search 结果里，按 full_name 合并并保留更大涨幅。"""
    merged: dict[str, GithubRepository] = {}
    for group in groups:
        for repo in group:
            existing = merged.get(repo.full_name)
            if existing is None or repo.stars_gained > existing.stars_gained:
                merged[repo.full_name] = repo
    return list(merged.values())
