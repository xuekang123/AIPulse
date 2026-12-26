"""SQLite 连接与表结构：整个应用只用这一个轻量持久层，便于后续替换为 Postgres。

带一个极简迁移器：老库缺列时自动 ALTER TABLE，避免升级后必须删库。
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.logging_config import get_logger
from app.core.settings import get_settings

logger = get_logger(__name__)

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS news_articles (
        id                TEXT PRIMARY KEY,
        url_hash          TEXT UNIQUE NOT NULL,
        title             TEXT NOT NULL,
        url               TEXT NOT NULL,
        source_name       TEXT NOT NULL,
        source_kind       TEXT NOT NULL,
        company_key       TEXT NOT NULL,
        category          TEXT NOT NULL,
        published_at      TEXT NOT NULL,
        raw_snippet       TEXT DEFAULT '',
        ai_summary        TEXT DEFAULT '',
        summary_mode      TEXT DEFAULT 'excerpt',
        importance_score  INTEGER DEFAULT 50,
        tags              TEXT DEFAULT '',
        language           TEXT DEFAULT 'en',
        is_stale_snapshot  INTEGER DEFAULT 0,
        fetched_at        TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_news_published_at ON news_articles(published_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_news_company ON news_articles(company_key)",
    "CREATE INDEX IF NOT EXISTS idx_news_category ON news_articles(category)",
    """
    CREATE TABLE IF NOT EXISTS github_star_snapshots (
        full_name    TEXT NOT NULL,
        stars        INTEGER NOT NULL,
        forks        INTEGER DEFAULT 0,
        language     TEXT,
        description  TEXT DEFAULT '',
        html_url     TEXT DEFAULT '',
        captured_at  TEXT NOT NULL,
        PRIMARY KEY (full_name, captured_at)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_snapshot_captured_at ON github_star_snapshots(captured_at DESC)",
    """
    CREATE TABLE IF NOT EXISTS github_leaderboard_snapshots (
        digest_date  TEXT NOT NULL,
        period       TEXT NOT NULL,
        captured_at  TEXT NOT NULL,
        payload      TEXT NOT NULL,
        PRIMARY KEY (digest_date, period)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS daily_digests (
        digest_date  TEXT PRIMARY KEY,
        generated_at TEXT NOT NULL,
        payload      TEXT NOT NULL
    )
    """,
    # 详情页的富化结果：翻译 / 正文抓取 / 解读都落库缓存，避免每次打开都打模型或第三方站点
    """
    CREATE TABLE IF NOT EXISTS article_translations (
        article_id  TEXT PRIMARY KEY,
        title_zh    TEXT DEFAULT '',
        summary_zh  TEXT DEFAULT '',
        source      TEXT DEFAULT 'none',
        model       TEXT DEFAULT '',
        note        TEXT DEFAULT '',
        created_at  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS article_contents (
        article_id  TEXT PRIMARY KEY,
        ok          INTEGER DEFAULT 0,
        text        TEXT DEFAULT '',
        note        TEXT DEFAULT '',
        fetched_at  TEXT NOT NULL,
        source      TEXT DEFAULT '',
        translation_zh     TEXT DEFAULT '',
        translation_note   TEXT DEFAULT '',
        translation_source TEXT DEFAULT ''
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS article_insights (
        article_id  TEXT PRIMARY KEY,
        mode        TEXT DEFAULT 'rule',
        payload     TEXT NOT NULL,
        model       TEXT DEFAULT '',
        created_at  TEXT NOT NULL
    )
    """,
    # 正文按段分块的译文缓存：前端滚动到哪、翻到哪，不必一次翻完整篇
    """
    CREATE TABLE IF NOT EXISTS article_content_chunks (
        article_id   TEXT NOT NULL,
        chunk_index  INTEGER NOT NULL,
        text_hash    TEXT NOT NULL,
        text_zh      TEXT DEFAULT '',
        source       TEXT DEFAULT 'none',
        model        TEXT DEFAULT '',
        created_at   TEXT NOT NULL,
        PRIMARY KEY (article_id, chunk_index)
    )
    """,
    # v0.10 仓库详情页：README / 元信息 / 热门 Issue / 项目解读各存一份，
    # 避免每开一次页面都打 GitHub（未配 token 每小时只有 60 次）或重复调模型
    """
    CREATE TABLE IF NOT EXISTS github_repo_cache (
        full_name   TEXT NOT NULL,
        kind        TEXT NOT NULL,
        payload     TEXT NOT NULL,
        fetched_at  TEXT NOT NULL,
        PRIMARY KEY (full_name, kind)
    )
    """,
)

# 老库补列：(表名, 列名, 列定义)
COLUMN_MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    ("news_articles", "summary_mode", "TEXT DEFAULT 'excerpt'"),
    # v0.4：正文译文也落缓存，避免每次打开详情页都重新调用模型
    ("article_contents", "source", "TEXT DEFAULT ''"),
    ("article_contents", "translation_zh", "TEXT DEFAULT ''"),
    ("article_contents", "translation_note", "TEXT DEFAULT ''"),
    ("article_contents", "translation_source", "TEXT DEFAULT ''"),
)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    settings = get_settings()
    path: Path = settings.sqlite_path
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def _ensure_columns(connection: sqlite3.Connection) -> None:
    for table, column, definition in COLUMN_MIGRATIONS:
        existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
        if column not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            logger.info("migrated: %s.%s added", table, column)


def initialize_database() -> None:
    with connect() as connection:
        for statement in SCHEMA_STATEMENTS:
            connection.execute(statement)
        _ensure_columns(connection)
    logger.debug("SQLite schema ready at %s", get_settings().sqlite_path)
