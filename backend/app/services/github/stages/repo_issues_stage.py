"""热门 Issue 阶段：按评论数取 open 状态的前几条，排除 PR，供「社区在关心什么」模块。

Issue 只能走 api.github.com（raw 没有这个数据）。未配置 token 时每小时 60 次，
配额用尽属于常见状态，因此这里把结果分成四态并如实返回：
`ok` / `empty` / `quota`（附恢复时间）/ `failed`（附原因）。前端的文案与引导都按状态分支。
"""

from datetime import datetime, timedelta, timezone

from app.core.logging_config import get_logger
from app.repositories.github_repo_cache_repository import (
    CACHE_KIND_ISSUES,
    clear_repo_cache,
    load_repo_cache,
    save_repo_cache,
)
from app.tools.github_repo_api_tool import GithubQuotaExceeded, fetch_hot_issues

logger = get_logger(__name__)

ISSUES_TTL = timedelta(hours=3)
ISSUE_LIMIT = 8


def build_repo_issues(owner: str, repo: str, refresh: bool = False) -> dict:
    full_name = f"{owner}/{repo}"
    if refresh:
        clear_repo_cache(full_name, CACHE_KIND_ISSUES)
    else:
        cached = load_repo_cache(full_name, CACHE_KIND_ISSUES)
        if cached is not None:
            payload, fetched_at = cached
            if fetched_at > datetime.now(timezone.utc) - ISSUES_TTL:
                return payload

    fetched_at = datetime.now(timezone.utc).isoformat()
    try:
        items = fetch_hot_issues(owner, repo, limit=ISSUE_LIMIT)
        payload = {
            "state": "ok" if items else "empty",
            "items": items,
            "note": "" if items else "这个仓库当前没有 open 状态的 Issue（也可能是把讨论关到 Discussions 了）。",
            "fetched_at": fetched_at,
        }
    except GithubQuotaExceeded as error:
        payload = {
            "state": "quota",
            "items": [],
            "note": f"{error}。配置 AI_PULSE_GITHUB_TOKEN 后可提到每小时 5000 次，Issues 列表会立刻可用。",
            "fetched_at": fetched_at,
        }
    except FileNotFoundError as error:
        payload = {"state": "empty", "items": [], "note": str(error), "fetched_at": fetched_at}
    except Exception as error:  # noqa: BLE001
        logger.info("issues stage failed %s: %s", full_name, error)
        payload = {
            "state": "failed",
            "items": [],
            "note": f"Issues 这次没取到（{str(error)[:140]}），其他模块不受影响。",
            "fetched_at": fetched_at,
        }

    save_repo_cache(full_name, CACHE_KIND_ISSUES, payload)
    return payload
