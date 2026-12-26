"""详情页富化数据的存取：翻译、正文抓取、AI 解读三张缓存表。

为什么单独建表而不是往 news_articles 加列：这些字段是「按需生成、可失效、可重算」的派生数据，
和采集到的原始条目生命周期不同（模型换了就要重翻），分表才能整体清空重算而不动原文。
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.repositories.sqlite_database import connect


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ContentChunkRecord:
    """正文分块译文：一条记录 = 原文第 N 段的中文。"""

    article_id: str
    chunk_index: int
    text_hash: str = ""
    text_zh: str = ""
    source: str = "none"  # llm | machine | none
    model: str = ""
    created_at: str = ""


@dataclass
class TranslationRecord:
    article_id: str
    title_zh: str = ""
    summary_zh: str = ""
    source: str = "none"  # llm | machine | none
    model: str = ""
    note: str = ""
    created_at: str = ""

    @property
    def is_empty(self) -> bool:
        return not self.title_zh and not self.summary_zh


@dataclass
class ContentRecord:
    article_id: str
    ok: bool = False
    text: str = ""
    note: str = ""
    fetched_at: str = ""
    # 正文来源：page=直接抓原页面，feed=站点拦抓后取自该站 RSS 全文，空=没抓到
    source: str = ""
    # 正文中文译文（节选）单独存：翻译模型换了可以重算，不必重抓网页
    translation_zh: str = ""
    translation_note: str = ""
    translation_source: str = ""  # llm | machine | none


@dataclass
class InsightRecord:
    article_id: str
    mode: str = "rule"
    payload: dict = field(default_factory=dict)
    model: str = ""
    created_at: str = ""


def get_translation(article_id: str) -> TranslationRecord | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM article_translations WHERE article_id = ?", (article_id,)
        ).fetchone()
    if row is None:
        return None
    return TranslationRecord(
        article_id=row["article_id"],
        title_zh=row["title_zh"] or "",
        summary_zh=row["summary_zh"] or "",
        source=row["source"] or "none",
        model=row["model"] or "",
        note=row["note"] or "",
        created_at=row["created_at"],
    )


def get_translations(article_ids: list[str]) -> dict[str, TranslationRecord]:
    """批量取译文：列表页一次要几十条，逐条查会开几十次连接。"""
    if not article_ids:
        return {}
    placeholders = ",".join("?" for _ in article_ids)
    with connect() as connection:
        rows = connection.execute(
            f"SELECT * FROM article_translations WHERE article_id IN ({placeholders})",
            tuple(article_ids),
        ).fetchall()
    return {
        row["article_id"]: TranslationRecord(
            article_id=row["article_id"],
            title_zh=row["title_zh"] or "",
            summary_zh=row["summary_zh"] or "",
            source=row["source"] or "none",
            model=row["model"] or "",
            note=row["note"] or "",
            created_at=row["created_at"],
        )
        for row in rows
    }


def save_translation(record: TranslationRecord) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO article_translations (article_id, title_zh, summary_zh, source, model, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(article_id) DO UPDATE SET
                title_zh = excluded.title_zh,
                summary_zh = excluded.summary_zh,
                source = excluded.source,
                model = excluded.model,
                note = excluded.note,
                created_at = excluded.created_at
            """,
            (
                record.article_id,
                record.title_zh,
                record.summary_zh,
                record.source,
                record.model,
                record.note,
                record.created_at or _now_iso(),
            ),
        )


def get_content(article_id: str) -> ContentRecord | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM article_contents WHERE article_id = ?", (article_id,)
        ).fetchone()
    if row is None:
        return None
    keys = row.keys()
    return ContentRecord(
        article_id=row["article_id"],
        ok=bool(row["ok"]),
        text=row["text"] or "",
        note=row["note"] or "",
        fetched_at=row["fetched_at"],
        source=(row["source"] or "") if "source" in keys else "",
        translation_zh=(row["translation_zh"] or "") if "translation_zh" in keys else "",
        translation_note=(row["translation_note"] or "") if "translation_note" in keys else "",
        translation_source=(row["translation_source"] or "") if "translation_source" in keys else "",
    )


def save_content(record: ContentRecord) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO article_contents (
                article_id, ok, text, note, fetched_at, source,
                translation_zh, translation_note, translation_source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(article_id) DO UPDATE SET
                ok = excluded.ok,
                text = excluded.text,
                note = excluded.note,
                fetched_at = excluded.fetched_at,
                source = excluded.source,
                translation_zh = excluded.translation_zh,
                translation_note = excluded.translation_note,
                translation_source = excluded.translation_source
            """,
            (
                record.article_id,
                int(record.ok),
                record.text,
                record.note,
                record.fetched_at or _now_iso(),
                record.source,
                record.translation_zh,
                record.translation_note,
                record.translation_source,
            ),
        )


def get_content_chunks(article_id: str, text_hash: str) -> dict[int, ContentChunkRecord]:
    """取某篇已缓存的正文分块译文；text_hash 不一致说明正文变了，旧译文一律不用。"""
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM article_content_chunks WHERE article_id = ? AND text_hash = ?",
            (article_id, text_hash),
        ).fetchall()
    return {
        row["chunk_index"]: ContentChunkRecord(
            article_id=row["article_id"],
            chunk_index=row["chunk_index"],
            text_hash=row["text_hash"],
            text_zh=row["text_zh"] or "",
            source=row["source"] or "none",
            model=row["model"] or "",
            created_at=row["created_at"],
        )
        for row in rows
    }


def save_content_chunk(record: ContentChunkRecord) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO article_content_chunks (
                article_id, chunk_index, text_hash, text_zh, source, model, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(article_id, chunk_index) DO UPDATE SET
                text_hash = excluded.text_hash,
                text_zh = excluded.text_zh,
                source = excluded.source,
                model = excluded.model,
                created_at = excluded.created_at
            """,
            (
                record.article_id,
                record.chunk_index,
                record.text_hash,
                record.text_zh,
                record.source,
                record.model,
                record.created_at or _now_iso(),
            ),
        )


def get_insight(article_id: str) -> InsightRecord | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM article_insights WHERE article_id = ?", (article_id,)
        ).fetchone()
    if row is None:
        return None
    try:
        payload = json.loads(row["payload"])
    except json.JSONDecodeError:
        payload = {}
    return InsightRecord(
        article_id=row["article_id"],
        mode=row["mode"] or "rule",
        payload=payload if isinstance(payload, dict) else {},
        model=row["model"] or "",
        created_at=row["created_at"],
    )


def save_insight(record: InsightRecord) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO article_insights (article_id, mode, payload, model, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(article_id) DO UPDATE SET
                mode = excluded.mode,
                payload = excluded.payload,
                model = excluded.model,
                created_at = excluded.created_at
            """,
            (
                record.article_id,
                record.mode,
                json.dumps(record.payload, ensure_ascii=False),
                record.model,
                record.created_at or _now_iso(),
            ),
        )
