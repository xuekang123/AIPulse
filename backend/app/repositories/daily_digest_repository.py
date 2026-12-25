"""日报存取：整份日报以 JSON 快照方式落库，读接口优先返回当天最新一份。"""

from datetime import date

from app.domain.models.daily_digest import DailyDigest
from app.repositories.sqlite_database import connect


def save_digest(digest: DailyDigest) -> None:
    payload = digest.model_dump_json()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO daily_digests (digest_date, generated_at, payload)
            VALUES (?, ?, ?)
            ON CONFLICT(digest_date) DO UPDATE SET
                generated_at = excluded.generated_at,
                payload = excluded.payload
            """,
            (digest.digest_date.isoformat(), digest.generated_at.isoformat(), payload),
        )


def get_digest_by_date(digest_date: date) -> DailyDigest | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM daily_digests WHERE digest_date = ?",
            (digest_date.isoformat(),),
        ).fetchone()
    return DailyDigest.model_validate_json(row["payload"]) if row else None


def get_latest_digest() -> DailyDigest | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM daily_digests ORDER BY digest_date DESC LIMIT 1"
        ).fetchone()
    return DailyDigest.model_validate_json(row["payload"]) if row else None


def list_digest_dates(limit: int = 30) -> list[str]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT digest_date FROM daily_digests ORDER BY digest_date DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [row["digest_date"] for row in rows]


def find_article_url_in_snapshots(article_id: str, limit: int = 14) -> str | None:
    """在最近若干份日报快照里找某个条目 id 对应的原文 URL（幂等兜底用）。"""
    with connect() as connection:
        rows = connection.execute(
            "SELECT payload FROM daily_digests ORDER BY digest_date DESC LIMIT ?",
            (limit,),
        ).fetchall()
    for row in rows:
        digest = DailyDigest.model_validate_json(row["payload"])
        for article in digest.news:
            if article.id == article_id:
                return article.url
    return None
