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


@router.get("/repositories/{full_name:path}", response_model=GithubRepositoryOut)
def read_repository(full_name: str) -> GithubRepositoryOut:
    """仓库详情：给站内 /repo/:owner/:name 页面用，优先日榜、其次周榜。

    仓库链接也不再直跳 GitHub —— 站内详情页左侧给涨星/语言/描述，右侧内嵌仓库页面，
    GitHub 禁止 iframe 时降级为「在浏览器打开」按钮。
    """
    digest = load_latest_digest()
    if digest is None:
        raise HTTPException(status_code=404, detail="还没有日报数据，请先调用 POST /api/digest/refresh")
    target = full_name.strip().lower()
    for candidates in (digest.github_daily, digest.github_weekly):
        for repository in candidates:
            if repository.full_name.lower() == target:
                return to_github_repository_out(repository)
    raise HTTPException(status_code=404, detail=f"当前榜单里没有 {full_name}，可能是它已掉出榜单")
