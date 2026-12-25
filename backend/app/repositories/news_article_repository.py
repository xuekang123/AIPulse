"""新闻存取：按 URL 去重入库，支持公司 / 分类 / 渠道 / 关键词 / 时间窗过滤与分页。"""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.repositories.sqlite_database import connect


@dataclass
class UpsertResult:
    """区分「真正新增」与「已有条目被更新」，用于让执行轨迹说得准确。"""

    inserted: int = 0
    updated: int = 0
    summary_filled: int = 0
    #: 原始 URL → 数据库中的真实 id。外部对象（本次新抓的 NewsArticle 带着新 uuid）
    #: 必须用这里的结果把 id 对齐，否则内存对象指向一行从未落库的记录，
    #: 日报快照里存下这个 id 后，详情页一律 404。
    id_by_url: dict[str, str] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return self.inserted + self.updated


def normalized_url_key(url: str) -> str:
    """URL 归一化键：去查询串、统一大小写，作为「同一条新闻」的判定口径。"""
    return url.split("?")[0].strip().lower()


def _url_hash(url: str) -> str:
    return hashlib.sha256(url.strip().lower().encode("utf-8")).hexdigest()[:32]


def get_article_by_url(url: str) -> NewsArticle | None:
    """按 URL 反查条目：日报快照里的旧 id 失效时，用它回到当前那一行。"""
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM news_articles WHERE url_hash = ?", (_url_hash(url),)
        ).fetchone()
    return _row_to_article(row) if row else None


def upsert_articles(articles: list[NewsArticle]) -> UpsertResult:
    if not articles:
        return UpsertResult()

    result = UpsertResult()
    with connect() as connection:
        for article in articles:
            url_hash = _url_hash(article.url)
            existing = connection.execute(
                "SELECT id, ai_summary FROM news_articles WHERE url_hash = ?", (url_hash,)
            ).fetchone()
            # 冲突时数据库保留旧 id，本次对象却是新 uuid；统一以库里那一行为准
            canonical_id = existing["id"] if existing else article.id
            result.id_by_url[article.url] = canonical_id

            connection.execute(
                """
                INSERT INTO news_articles (
                    id, url_hash, title, url, source_name, source_kind, company_key, category,
                    published_at, raw_snippet, ai_summary, summary_mode, importance_score, tags,
                    language, is_stale_snapshot, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url_hash) DO UPDATE SET
                    title = excluded.title,
                    raw_snippet = excluded.raw_snippet,
                    ai_summary = CASE
                        WHEN excluded.ai_summary != '' THEN excluded.ai_summary
                        ELSE news_articles.ai_summary
                    END,
                    summary_mode = CASE
                        WHEN excluded.ai_summary != '' THEN excluded.summary_mode
                        ELSE news_articles.summary_mode
                    END,
                    category = excluded.category,
                    company_key = excluded.company_key,
                    importance_score = MAX(excluded.importance_score, news_articles.importance_score),
                    tags = excluded.tags,
                    is_stale_snapshot = excluded.is_stale_snapshot,
                    -- 每次抓到时刷新 fetched_at：这是「最近一次确认它仍然存在」的时间
                    fetched_at = excluded.fetched_at
                """,
                (
                    canonical_id,
                    url_hash,
                    article.title,
                    article.url,
                    article.source_name,
                    article.source_kind,
                    article.company_key,
                    article.category,
                    article.published_at.isoformat(),
                    article.raw_snippet,
                    article.ai_summary,
                    article.summary_mode,
                    article.importance_score,
                    ",".join(article.tags),
                    article.language,
                    int(article.is_stale_snapshot),
                    article.fetched_at.isoformat(),
                ),
            )

            if existing is None:
                result.inserted += 1
            else:
                result.updated += 1
                if not existing["ai_summary"] and article.ai_summary:
                    result.summary_filled += 1
    return result


def _window_clause(
    windows: dict[str, int] | None,
    default_hours: int | None = None,
    reference_time: datetime | None = None,
) -> tuple[str, list[object]]:
    """按渠道各自的窗口过滤（官方 72h / 访谈 168h / 其余 default_hours）。

    与日报口径完全一致，避免列表页和日报出现 24 vs 43 的条数错位（验收清单 D-06）。

    ``reference_time``：窗口的锚点。传日报的生成时间时，列表复现的就是那份日报的
    同一批条目；不传则以当前时间为锚点。不锚定的话，条目会随时间自然滑出窗口
    （实测 19:55 生成的日报里有一条官方博客 71.9h，20:10 再看列表就变 42 条，
    用户会以为是数据丢失）。
    """
    if not windows:
        return "", []
    now = reference_time or datetime.now(timezone.utc)

    def _iso(hours: int) -> str:
        return datetime.fromtimestamp(now.timestamp() - hours * 3600, tz=timezone.utc).isoformat()

    clauses: list[str] = []
    params: list[object] = []
    for kind, hours in windows.items():
        clauses.append("(source_kind = ? AND published_at >= ?)")
        params.extend([kind, _iso(hours)])
    if default_hours:
        placeholders = ", ".join("?" for _ in windows)
        clauses.append(f"(source_kind NOT IN ({placeholders}) AND published_at >= ?)")
        params.extend([*windows.keys(), _iso(default_hours)])
    return f"({' OR '.join(clauses)})", params


def _build_filters(
    company_key: str | None,
    category: str | None,
    source_kind: str | None,
    keyword: str | None,
    lookback_hours: int | None,
    windows: dict[str, int] | None = None,
    default_hours: int | None = None,
    reference_time: datetime | None = None,
) -> tuple[str, list[object]]:
    clauses: list[str] = []
    params: list[object] = []
    if company_key:
        clauses.append("company_key = ?")
        params.append(company_key)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if source_kind:
        clauses.append("source_kind = ?")
        params.append(source_kind)
    if keyword:
        clauses.append("(title LIKE ? OR raw_snippet LIKE ? OR ai_summary LIKE ?)")
        like = f"%{keyword}%"
        params.extend([like, like, like])
    if lookback_hours:
        threshold = datetime.now(timezone.utc).timestamp() - lookback_hours * 3600
        clauses.append("published_at >= ?")
        params.append(datetime.fromtimestamp(threshold, tz=timezone.utc).isoformat())
    elif windows:
        clause, window_params = _window_clause(windows, default_hours, reference_time)
        clauses.append(clause)
        params.extend(window_params)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


def list_articles(
    company_key: str | None = None,
    category: str | None = None,
    source_kind: str | None = None,
    keyword: str | None = None,
    lookback_hours: int | None = None,
    limit: int = 60,
    offset: int = 0,
    windows: dict[str, int] | None = None,
    default_hours: int | None = None,
    reference_time: datetime | None = None,
) -> list[NewsArticle]:
    where, params = _build_filters(
        company_key, category, source_kind, keyword, lookback_hours, windows, default_hours, reference_time
    )
    sql = f"""
        SELECT * FROM news_articles {where}
        ORDER BY published_at DESC, importance_score DESC
        LIMIT ? OFFSET ?
    """
    with connect() as connection:
        rows = connection.execute(sql, [*params, limit, offset]).fetchall()
    return [_row_to_article(row) for row in rows]


def count_articles(
    company_key: str | None = None,
    category: str | None = None,
    source_kind: str | None = None,
    keyword: str | None = None,
    lookback_hours: int | None = None,
    windows: dict[str, int] | None = None,
    default_hours: int | None = None,
    reference_time: datetime | None = None,
) -> int:
    where, params = _build_filters(
        company_key, category, source_kind, keyword, lookback_hours, windows, default_hours, reference_time
    )
    with connect() as connection:
        row = connection.execute(f"SELECT COUNT(*) AS c FROM news_articles {where}", params).fetchone()
    return int(row["c"])


def count_total_articles() -> int:
    return count_articles()


def get_article(article_id: str) -> NewsArticle | None:
    with connect() as connection:
        row = connection.execute("SELECT * FROM news_articles WHERE id = ?", (article_id,)).fetchone()
    return _row_to_article(row) if row else None


def list_recent_articles(lookback_hours: int, limit: int = 200) -> list[NewsArticle]:
    """按时间窗取回已入库条目：用于「本次抓取抖动」时补齐当日窗口，保证日报不缩水。"""
    return list_articles(lookback_hours=lookback_hours, limit=limit)


def list_top_articles(lookback_days: int = 30, limit: int = 8) -> list[NewsArticle]:
    """按月窗口取「重要度最高」的条目：首页「近一个月最热」板块的数据源。

    与 list_articles 的区别只有排序：这里按重要度降序（同分再看发布时间），
    因为月度回顾要的是「最值得回看」，不是「最新」。
    """
    threshold = datetime.fromtimestamp(
        datetime.now(timezone.utc).timestamp() - lookback_days * 86400, tz=timezone.utc
    ).isoformat()
    sql = """
        SELECT * FROM news_articles
        WHERE published_at >= ?
        ORDER BY importance_score DESC, published_at DESC
        LIMIT ?
    """
    with connect() as connection:
        rows = connection.execute(sql, (threshold, limit)).fetchall()
    return [_row_to_article(row) for row in rows]


def count_articles_in_days(lookback_days: int = 30) -> int:
    """月窗口内的收录总量（首页板块用来标注口径）。"""
    threshold = datetime.fromtimestamp(
        datetime.now(timezone.utc).timestamp() - lookback_days * 86400, tz=timezone.utc
    ).isoformat()
    with connect() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS c FROM news_articles WHERE published_at >= ?", (threshold,)
        ).fetchone()
    return int(row["c"])


COUNTABLE_COLUMNS = {"company_key": "company_key", "category": "category"}


def count_by_dimension_in_days(column: str = "company_key", lookback_days: int = 30, limit: int = 5) -> list[tuple[str, int]]:
    """月窗口内按公司 / 分类计数：首页板块用来说「这个月谁最刷屏」。

    ``column`` 只接受白名单里的列名，避免把外部参数拼进 SQL。
    """
    if column not in COUNTABLE_COLUMNS:
        raise ValueError(f"不支持的统计维度：{column}")
    threshold = datetime.fromtimestamp(
        datetime.now(timezone.utc).timestamp() - lookback_days * 86400, tz=timezone.utc
    ).isoformat()
    sql = f"""
        SELECT {COUNTABLE_COLUMNS[column]} AS key, COUNT(*) AS total
        FROM news_articles
        WHERE published_at >= ?
        GROUP BY key
        ORDER BY total DESC
        LIMIT ?
    """
    with connect() as connection:
        rows = connection.execute(sql, (threshold, limit)).fetchall()
    return [(row["key"], int(row["total"])) for row in rows]


def _row_to_article(row) -> NewsArticle:
    return NewsArticle(
        id=row["id"],
        title=row["title"],
        url=row["url"],
        source_name=row["source_name"],
        source_kind=SourceKind(row["source_kind"]),
        company_key=row["company_key"],
        category=NewsCategory(row["category"]),
        published_at=datetime.fromisoformat(row["published_at"]),
        raw_snippet=row["raw_snippet"] or "",
        ai_summary=row["ai_summary"] or "",
        summary_mode=row["summary_mode"] or "excerpt",
        importance_score=row["importance_score"],
        tags=[tag for tag in (row["tags"] or "").split(",") if tag],
        language=row["language"] or "en",
        is_stale_snapshot=bool(row["is_stale_snapshot"]),
        fetched_at=datetime.fromisoformat(row["fetched_at"]),
    )
