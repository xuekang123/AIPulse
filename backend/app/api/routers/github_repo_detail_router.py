"""GitHub 仓库详情页的分阶段接口：/api/github/repositories/{owner}/{repo}/{stage}

为什么不让一个接口返回全部：README 要出网（1~3s）、Issue 可能被限流、AI 解读要调模型（5~20s），
合成一个接口就得等最慢的那块。拆开后页面标题与榜单数据毫秒级先出，其余各块谁先好谁先上屏。
"""

from fastapi import APIRouter, HTTPException, Query

from app.api.schemas.github_repo_detail_schemas import (
    RepoInsightOut,
    RepoIssuesOut,
    RepoOverviewOut,
    RepoReadmeOut,
)
from app.services.github.stages.repo_insight_stage import build_repo_insight
from app.services.github.stages.repo_issues_stage import build_repo_issues
from app.services.github.stages.repo_overview_stage import build_repo_overview
from app.services.github.stages.repo_readme_stage import build_repo_readme

router = APIRouter(prefix="/github/repositories/{owner}/{repo}", tags=["github"])

_REFRESH_QUERY = Query(default=False, description="true 时忽略该模块的缓存并重新抓取 / 重新解读")


def _not_found(owner: str, repo: str) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=f"当前榜单里没有 {owner}/{repo}，可能是它已掉出榜单；仓库详情只在最新日报的双榜范围内可查",
    )


@router.get("/overview", response_model=RepoOverviewOut, summary="阶段 1：仓库概览（毫秒级）")
def read_repo_overview(owner: str, repo: str, refresh: bool = _REFRESH_QUERY) -> RepoOverviewOut:
    try:
        payload = build_repo_overview(owner, repo, refresh=refresh)
    except LookupError as error:
        raise _not_found(owner, repo) from error
    return RepoOverviewOut(**payload)


@router.get("/readme", response_model=RepoReadmeOut, summary="阶段 2：README 原文与章节大纲")
def read_repo_readme(
    owner: str,
    repo: str,
    refresh: bool = _REFRESH_QUERY,
    path: str = Query(
        default="",
        description="同仓库内的其它 markdown 文件（如 README.zh-CN.md）：README 里的中英文切换在站内原地打开",
    ),
) -> RepoReadmeOut:
    return RepoReadmeOut(**build_repo_readme(owner, repo, refresh=refresh, path=path))


@router.get("/issues", response_model=RepoIssuesOut, summary="阶段 3：热门 Issue（可能被 GitHub 限流）")
def read_repo_issues(owner: str, repo: str, refresh: bool = _REFRESH_QUERY) -> RepoIssuesOut:
    return RepoIssuesOut(**build_repo_issues(owner, repo, refresh=refresh))


@router.get("/insight", response_model=RepoInsightOut, summary="阶段 4：AI 项目解读（依赖 README 与 Issue）")
def read_repo_insight(owner: str, repo: str, refresh: bool = _REFRESH_QUERY) -> RepoInsightOut:
    try:
        payload = build_repo_insight(owner, repo, refresh=refresh)
    except LookupError as error:
        raise _not_found(owner, repo) from error
    return RepoInsightOut(**{key: value for key, value in payload.items() if key != "basis"})
