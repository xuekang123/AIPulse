"""榜单快照库：同一日期同一周期只保留一份冻结榜单，避免同一天多次刷新导致排名跳变。

验收清单 D-08 的根因是「每刷新一次就重抓重排」。这里把结果按 (digest_date, period) 冻结：
定时刷新与手动刷新默认复用当日快照，只有显式 force 才重抓。
"""

import json
from datetime import date, datetime, timedelta

from app.core.logging_config import get_logger
from app.domain.enums.trending_period import TrendingPeriod
from app.domain.models.github_repository import GithubRepository
from app.repositories.sqlite_database import connect

logger = get_logger(__name__)


def load_frozen_leaderboard(
    digest_date: date, period: TrendingPeriod
) -> tuple[list[GithubRepository], datetime] | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT captured_at, payload FROM github_leaderboard_snapshots WHERE digest_date = ? AND period = ?",
            (digest_date.isoformat(), period.value),
        ).fetchone()
    if row is None:
        return None
    try:
        payload = json.loads(row["payload"])
        repositories = [GithubRepository.model_validate(item) for item in payload]
    except Exception as error:  # noqa: BLE001 - 快照损坏时退回实时抓取
        logger.warning("frozen leaderboard unreadable (%s/%s): %s", digest_date, period, error)
        return None
    return repositories, datetime.fromisoformat(row["captured_at"])


def list_board_appearances(days: int = 30, limit: int = 8) -> list[dict]:
    """月窗口「上榜次数」榜：同一仓库在多少份日榜快照里出现过。

    Star 增量需要同一仓库至少两次快照才能算；刚部署的前几天没有增量数据，
    这里用上榜次数兜底，让首页月度板块在数据积累期也有真实可查的内容。
    """
    threshold = (date.today() - timedelta(days=days)).isoformat()
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT digest_date, period, captured_at, payload
            FROM github_leaderboard_snapshots
            WHERE digest_date >= ? AND period = ?
            ORDER BY digest_date DESC
            """,
            (threshold, TrendingPeriod.DAILY.value),
        ).fetchall()

    appearances: dict[str, int] = {}
    latest_repo: dict[str, dict] = {}
    for row in rows:
        try:
            payload = json.loads(row["payload"])
        except Exception:  # noqa: BLE001 - 单份快照损坏不影响整体统计
            continue
        for item in payload:
            full_name = str(item.get("full_name") or "")
            if not full_name:
                continue
            appearances[full_name] = appearances.get(full_name, 0) + 1
            latest_repo[full_name] = item  # 按日期倒序遍历，最后写入的就是最新那份

    ranked = sorted(appearances.items(), key=lambda pair: pair[1], reverse=True)[:limit]
    return [
        {
            "full_name": full_name,
            "appearances": count,
            "stars": int(latest_repo[full_name].get("stars") or 0),
            "forks": int(latest_repo[full_name].get("forks") or 0),
            "language": str(latest_repo[full_name].get("language") or ""),
            "description": str(latest_repo[full_name].get("description") or ""),
            "html_url": str(latest_repo[full_name].get("html_url") or ""),
        }
        for full_name, count in ranked
    ]


def save_frozen_leaderboard(
    digest_date: date, period: TrendingPeriod, repositories: list[GithubRepository], captured_at: datetime
) -> None:
    payload = json.dumps([repo.model_dump(mode="json") for repo in repositories], ensure_ascii=False)
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO github_leaderboard_snapshots (digest_date, period, captured_at, payload)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(digest_date, period) DO UPDATE SET
                captured_at = excluded.captured_at,
                payload = excluded.payload
            """,
            (digest_date.isoformat(), period.value, captured_at.isoformat(), payload),
        )
