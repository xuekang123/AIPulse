"""仓库概览阶段：先给「榜单里的事实」，再用 GitHub 元信息补齐 Issue 数 / License / 创建时间。

为什么分两层：
- 榜单数据一定有（否则这条链接根本不该存在），所以标题、涨星、语言可以立刻返回；
- GitHub 元信息要走 api.github.com，未配 token 时每小时 60 次，被限流是常态而不是异常。
  拿不到就退回榜单字段，并在 `profile_note` 里写清缺了什么、怎么补，页面照常可读。
"""

from datetime import datetime, timedelta, timezone

from app.core.logging_config import get_logger
from app.repositories.github_repo_cache_repository import (
    CACHE_KIND_PROFILE,
    clear_repo_cache,
    load_repo_cache,
    save_repo_cache,
)
from app.services.github.github_repo_lookup_service import find_repository_in_latest_digest
from app.tools.github_repo_api_tool import GithubQuotaExceeded, fetch_repository_profile

logger = get_logger(__name__)

PROFILE_TTL = timedelta(hours=2)
# 失败也缓存一小会儿：配额用尽时每次打开页面都去打一次 API，只会白等 1.5 秒并继续烧配额
PROFILE_FAILURE_TTL = timedelta(minutes=10)


def _rank_entry(repository) -> dict | None:
    if repository is None:
        return None
    return {
        "period": repository.period.value,
        "rank": repository.rank,
        "stars_gained": repository.stars_gained,
        "stars_per_day": repository.stars_per_day,
        "growth_source": repository.growth_source,
        "captured_at": repository.captured_at.isoformat() if repository.captured_at else None,
    }


def _load_profile(full_name: str, refresh: bool) -> tuple[dict | None, str]:
    """返回 (元信息, 说明)。说明非空表示这次没拿到 API 数据，原因要展示给用户。"""
    if refresh:
        clear_repo_cache(full_name, CACHE_KIND_PROFILE)
    else:
        cached = load_repo_cache(full_name, CACHE_KIND_PROFILE)
        if cached is not None:
            payload, fetched_at = cached
            age = datetime.now(timezone.utc) - fetched_at
            if payload.get("failed"):
                if age < PROFILE_FAILURE_TTL:
                    return None, str(payload.get("note") or "")
            elif age < PROFILE_TTL:
                return payload, ""

    owner, repo = full_name.split("/", 1)
    try:
        profile = fetch_repository_profile(owner, repo)
    except GithubQuotaExceeded as error:
        note = f"{error}。配置 AI_PULSE_GITHUB_TOKEN 后每小时 5000 次，这些字段会立刻补全。"
        # 失败也要落缓存（短 TTL 由调用方按 failed 标记判断），避免每次刷新都去打已限流的接口
        save_repo_cache(full_name, CACHE_KIND_PROFILE, {"failed": True, "note": note})
        return None, note
    except Exception as error:  # noqa: BLE001 - 元信息缺失不影响主流程
        note = f"GitHub 元信息这次没取到（{type(error).__name__}: {str(error)[:120]}），下面用榜单数据兜底。"
        logger.info("repo profile failed %s: %s", full_name, error)
        save_repo_cache(full_name, CACHE_KIND_PROFILE, {"failed": True, "note": note})
        return None, note

    save_repo_cache(full_name, CACHE_KIND_PROFILE, profile)
    return profile, ""


def build_repo_overview(owner: str, repo: str, refresh: bool = False) -> dict:
    full_name = f"{owner}/{repo}"
    lookup = find_repository_in_latest_digest(full_name)
    if lookup is None:
        raise LookupError(f"当前榜单里没有 {full_name}，可能是它已掉出榜单")

    primary = lookup.repository
    profile, profile_note = _load_profile(primary.full_name, refresh)

    # 失败缓存也存了 failed 标记，这里当成「没有元信息」处理
    if profile is not None and profile.get("failed"):
        profile = None

    return {
        "full_name": primary.full_name,
        "owner": primary.owner,
        "repo_name": primary.repo_name,
        "description": (profile or {}).get("description") or primary.description,
        "html_url": primary.html_url,
        "language": (profile or {}).get("language") or primary.language,
        "topics": (profile or {}).get("topics") or primary.topics,
        "stars": (profile or {}).get("stars") or primary.stars,
        "forks": (profile or {}).get("forks") or primary.forks,
        "open_issues": (profile or {}).get("open_issues"),
        "watchers": (profile or {}).get("watchers"),
        "license": (profile or {}).get("license") or "",
        "homepage": (profile or {}).get("homepage") or "",
        "created_at": (profile or {}).get("created_at") or "",
        "pushed_at": (profile or {}).get("pushed_at") or "",
        "archived": bool((profile or {}).get("archived")),
        "size_kb": (profile or {}).get("size_kb"),
        "owner_avatar": (profile or {}).get("owner_avatar") or "",
        "digest_date": lookup.digest_date,
        "digest_generated_at": lookup.digest_generated_at,
        "daily": _rank_entry(lookup.daily),
        "weekly": _rank_entry(lookup.weekly),
        "profile_source": "github_api" if profile else "leaderboard",
        "profile_note": profile_note,
    }
