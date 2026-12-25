"""GitHub 榜单接口：默认复用最新日报里已算好的日/周涨星榜，避免每次请求都抓 GitHub。"""

from fastapi import APIRouter, HTTPException, Query

from app.api.mappers.github_mapper import to_github_repository_out, to_leaderboard_out
from app.api.schemas.github_schemas import GithubLeaderboardOut, GithubRepositoryOut
from app.domain.enums.trending_period import TrendingPeriod
from app.services.digest.daily_digest_service import load_latest_digest
from app.services.github.github_trending_service import build_leaderboard

router = APIRouter(prefix="/github", tags=["github"])


@router.get("/leaderboard", response_model=GithubLeaderboardOut)
def read_leaderboard(
    period: TrendingPeriod = Query(default=TrendingPeriod.DAILY, description="daily 或 weekly"),
    limit: int = Query(default=20, ge=1, le=50),
    refresh: bool = Query(default=False, description="true 时忽略当日冻结快照，重新抓取 GitHub"),
) -> GithubLeaderboardOut:
    if refresh:
        repositories, _ = build_leaderboard(period, force_refresh=True)
        return to_leaderboard_out(period, repositories[:limit])

    digest = load_latest_digest()
    if digest is None:
        raise HTTPException(status_code=404, detail="还没有日报数据，请先调用 POST /api/digest/refresh")
    source = digest.github_daily if period == TrendingPeriod.DAILY else digest.github_weekly
    return to_leaderboard_out(period, source[:limit])


@router.get("/repositories/{owner}/{repo}", response_model=GithubRepositoryOut)
def read_repository(owner: str, repo: str) -> GithubRepositoryOut:
    """榜单里的一行（兼容老链接）：完整仓库分析页见 /github/repositories/{owner}/{repo}/overview。

    这里刻意只匹配两段路径：早前用 `{full_name:path}` 会把 `/overview`、`/readme` 也吞进
    full_name，导致仓库分析页的四个阶段接口 404。
    """
    digest = load_latest_digest()
    if digest is None:
        raise HTTPException(status_code=404, detail="还没有日报数据，请先调用 POST /api/digest/refresh")
    target = f"{owner}/{repo}".strip().lower()
    for candidates in (digest.github_daily, digest.github_weekly):
        for repository in candidates:
            if repository.full_name.lower() == target:
                return to_github_repository_out(repository)
    raise HTTPException(status_code=404, detail=f"当前榜单里没有 {owner}/{repo}，可能是它已掉出榜单")
