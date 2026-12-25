"""榜单快照库：同一日期同一周期只保留一份冻结榜单，避免同一天多次刷新导致排名跳变。

验收清单 D-08 的根因是「每刷新一次就重抓重排」。这里把结果按 (digest_date, period) 冻结：
定时刷新与手动刷新默认复用当日快照，只有显式 force 才重抓。
"""

import json
from datetime import date, datetime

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
