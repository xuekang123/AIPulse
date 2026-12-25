"""GitHub 仓库详情的缓存读写：按 (仓库全名, 数据类型) 存一条 JSON。

为什么要单独一张表：
- README 动辄几万字，每次打开都去 raw 拉一遍既慢又浪费；
- 元信息与 Issue 走 api.github.com，未配置 token 时每小时只有 60 次，必须复用；
- 项目解读要调模型，同一份 README 没必要反复算。
TTL 不在这里判断，由各阶段自己决定（README 6 小时、Issue 3 小时、解读跟随 README 变化）。
"""

import json
from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.repositories.sqlite_database import connect

logger = get_logger(__name__)

CACHE_KIND_PROFILE = "profile"
CACHE_KIND_README = "readme"
CACHE_KIND_ISSUES = "issues"
CACHE_KIND_INSIGHT = "insight"


def load_repo_cache(full_name: str, kind: str) -> tuple[dict, datetime] | None:
    """返回 (payload, fetched_at)，没有缓存时返回 None。"""
    with connect() as connection:
        row = connection.execute(
            "SELECT payload, fetched_at FROM github_repo_cache WHERE full_name = ? AND kind = ?",
            (full_name.lower(), kind),
        ).fetchone()
    if row is None:
        return None
    try:
        payload = json.loads(row["payload"])
    except json.JSONDecodeError:
        logger.warning("repo cache payload broken: %s/%s", full_name, kind)
        return None
    try:
        fetched_at = datetime.fromisoformat(row["fetched_at"])
    except ValueError:
        fetched_at = datetime.now(timezone.utc)
    return payload, fetched_at


def save_repo_cache(full_name: str, kind: str, payload: dict) -> None:
    with connect() as connection:
        connection.execute(
            "INSERT INTO github_repo_cache (full_name, kind, payload, fetched_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(full_name, kind) DO UPDATE SET payload = excluded.payload, fetched_at = excluded.fetched_at",
            (
                full_name.lower(),
                kind,
                json.dumps(payload, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat(),
            ),
        )


def clear_repo_cache(full_name: str, kind: str | None = None) -> int:
    """强制刷新时用；kind=None 清掉该仓库的全部缓存。"""
    with connect() as connection:
        if kind is None:
            cursor = connection.execute("DELETE FROM github_repo_cache WHERE full_name = ?", (full_name.lower(),))
        else:
            cursor = connection.execute(
                "DELETE FROM github_repo_cache WHERE full_name = ? AND kind = ?", (full_name.lower(), kind)
            )
    return cursor.rowcount
