"""Star 快照库：涨星榜的「事实来源」。每次抓取都落一份快照，涨幅 = 当前 star - 历史基线。"""

from datetime import datetime, timedelta, timezone

from app.domain.models.github_repository import GithubRepository
from app.repositories.sqlite_database import connect


def record_snapshots(repositories: list[GithubRepository], captured_at: datetime) -> int:
    if not repositories:
        return 0
    stamp = captured_at.replace(microsecond=0).isoformat()
    written = 0
    with connect() as connection:
        for repo in repositories:
            connection.execute(
                """
                INSERT INTO github_star_snapshots (
                    full_name, stars, forks, language, description, html_url, captured_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(full_name, captured_at) DO UPDATE SET
                    stars = excluded.stars,
                    forks = excluded.forks
                """,
                (
                    repo.full_name,
                    repo.stars,
                    repo.forks,
                    repo.language,
                    repo.description,
                    repo.html_url,
                    stamp,
                ),
            )
            written += 1
    return written


def load_baseline_stars(full_names: list[str], hours_ago: int) -> dict[str, int]:
    """取「较目标时间点更早的最近一次快照」的 star 数，作为涨幅计算的基线。"""
    if not full_names:
        return {}
    threshold = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).replace(microsecond=0).isoformat()
    baselines: dict[str, int] = {}
    with connect() as connection:
        for full_name in full_names:
            row = connection.execute(
                """
                SELECT stars FROM github_star_snapshots
                WHERE full_name = ? AND captured_at <= ?
                ORDER BY captured_at DESC LIMIT 1
                """,
                (full_name, threshold),
            ).fetchone()
            if row is not None:
                baselines[full_name] = int(row["stars"])
    return baselines


def load_snapshot_history(full_name: str, limit: int = 30) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT stars, captured_at FROM github_star_snapshots
            WHERE full_name = ? ORDER BY captured_at DESC LIMIT ?
            """,
            (full_name, limit),
        ).fetchall()
    return [{"stars": row["stars"], "captured_at": row["captured_at"]} for row in rows]


def list_monthly_heat(days: int = 30, limit: int = 8) -> list[dict]:
    """月窗口 Star 增量榜：同一仓库期间最早与最新快照的差值，只算出现过 ≥2 次的。

    这是首页「近一个月最热」里开源侧的排序依据；口径与日榜/周榜一致（都来自
    github_star_snapshots），所以数字可回查，不是估算。
    """
    threshold = (datetime.now(timezone.utc) - timedelta(days=days)).replace(microsecond=0).isoformat()
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT full_name,
                   MIN(stars) AS first_stars,
                   MAX(stars) AS latest_stars,
                   MAX(stars) - MIN(stars) AS gained,
                   COUNT(*) AS samples
            FROM github_star_snapshots
            WHERE captured_at >= ?
            GROUP BY full_name
            HAVING samples >= 2 AND gained > 0
            ORDER BY gained DESC, latest_stars DESC
            LIMIT ?
            """,
            (threshold, limit),
        ).fetchall()
        results: list[dict] = []
        for row in rows:
            latest = connection.execute(
                """
                SELECT stars, forks, language, description, html_url
                FROM github_star_snapshots
                WHERE full_name = ? ORDER BY captured_at DESC LIMIT 1
                """,
                (row["full_name"],),
            ).fetchone()
            results.append(
                {
                    "full_name": row["full_name"],
                    "first_stars": int(row["first_stars"]),
                    "stars": int(row["latest_stars"]),
                    "gained": int(row["gained"]),
                    "samples": int(row["samples"]),
                    "forks": int(latest["forks"] or 0) if latest else 0,
                    "language": (latest["language"] or "") if latest else "",
                    "description": (latest["description"] or "") if latest else "",
                    "html_url": (latest["html_url"] or "") if latest else "",
                }
            )
    return results


def prune_snapshots(retention_days: int) -> int:
    threshold = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
    with connect() as connection:
        cursor = connection.execute("DELETE FROM github_star_snapshots WHERE captured_at < ?", (threshold,))
    return cursor.rowcount
