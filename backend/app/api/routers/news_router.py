"""新闻接口：支持公司、分类、渠道、关键词、时间窗过滤，返回真实总数并支持分页。"""

from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query

from app.api.mappers.news_mapper import to_news_article_out
from app.api.schemas.news_schemas import (
    ContentChunkBatchOut,
    ContentChunkOut,
    ContentChunkRequestIn,
    NewsArticleOut,
    NewsDetailOut,
    NewsListOut,
    NewsTranslationBatchIn,
    NewsTranslationBatchOut,
    NewsTranslationItemOut,
)
from app.core.settings import get_settings
from app.domain.enums.source_kind import SourceKind
from app.repositories.article_enrichment_repository import get_content
from app.repositories.daily_digest_repository import get_latest_digest
from app.repositories.news_article_repository import (
    count_articles,
    list_articles,
)
from app.services.content.content_extraction_service import fetch_content
from app.services.news.article_resolver_service import resolve_article
from app.services.news.news_detail_service import build_article_detail
from app.services.translation.content_chunk_service import describe_content, translate_chunks
from app.services.translation.translation_service import translate_pending

router = APIRouter(prefix="/news", tags=["news"])


def _digest_windows() -> tuple[dict[str, int], int]:
    """与日报同一套窗口配置：官方博客与访谈单独放宽，其余按新闻窗口。"""
    settings = get_settings()
    return (
        {
            SourceKind.OFFICIAL_BLOG.value: settings.official_lookback_hours,
            SourceKind.INTERVIEW.value: settings.interview_lookback_hours,
        },
        settings.news_lookback_hours,
    )


def _digest_reference_time() -> datetime | None:
    """窗口锚点取最新日报的生成时间，让「跟随日报口径」真正复现日报那一批条目。

    否则条目会随时间自然滑出窗口：实测 19:55 的日报有 43 条，20:10 打开列表变 42 条
    （一条 71.9h 的官方博客刚好越过 72h），用户会误判成数据丢了。

    再往前留 5 分钟容差：日报是「流水线开始抓取的时间」作锚点算出的窗口，而 generated_at
    是写库时间，两者差几分钟；卡在边界上的条目否则会在日报生成后几分钟内从列表消失
    （实测日报 49 条、列表 48 条，就是这种 1 分钟的边界差）。
    """
    digest = get_latest_digest()
    return digest.generated_at - timedelta(minutes=5) if digest else None


@router.get("", response_model=NewsListOut)
def read_news(
    company: str | None = Query(default=None, description="公司 key，如 anthropic"),
    category: str | None = Query(default=None, description="分类 key，如 model_release"),
    source_kind: str | None = Query(default=None, description="渠道类型，如 interview"),
    keyword: str | None = Query(default=None, description="标题 / 摘要关键词"),
    lookback_hours: int | None = Query(
        default=None,
        ge=1,
        le=24 * 30,
        description="统一时间窗；不传则按渠道窗口（新闻 24h / 官方 72h / 访谈 168h），与日报口径一致",
    ),
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=5000),
) -> NewsListOut:
    # 不传 lookback_hours 时使用与日报完全一致的分渠道窗口，并以日报生成时间为锚点（D-06）
    windows, default_hours = (None, None) if lookback_hours else _digest_windows()
    reference_time = None if lookback_hours else _digest_reference_time()
    total = count_articles(
        company_key=company,
        category=category,
        source_kind=source_kind,
        keyword=keyword,
        lookback_hours=lookback_hours,
        windows=windows,
        default_hours=default_hours,
        reference_time=reference_time,
    )
    articles = list_articles(
        company_key=company,
        category=category,
        source_kind=source_kind,
        keyword=keyword,
        lookback_hours=lookback_hours,
        limit=limit,
        offset=offset,
        windows=windows,
        default_hours=default_hours,
        reference_time=reference_time,
    )
    return NewsListOut(
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(articles) < total,
        items=[to_news_article_out(article) for article in articles],
    )


@router.get("/defaults")
def read_news_defaults() -> dict:
    """前端默认口径由后端统一给出，避免两边各写一个数。

    default_lookback_hours = 0 表示「跟随日报的分渠道窗口」，前端据此默认选中该口径。
    """
    settings = get_settings()
    return {
        "default_lookback_hours": 0,
        "news_lookback_hours": settings.news_lookback_hours,
        "official_lookback_hours": settings.official_lookback_hours,
        "interview_lookback_hours": settings.interview_lookback_hours,
        "page_size": 40,
    }


@router.post("/translations", response_model=NewsTranslationBatchOut)
def read_news_translations(payload: NewsTranslationBatchIn) -> NewsTranslationBatchOut:
    """列表页批量补译：只翻给定 id，每轮最多新翻 8 条（4 线程并发），其余返回 pending 让前端再要一轮。

    之所以做成「多轮增量」而不是一次性全译：翻译要出网或打模型，43 条同步翻会让首屏等十几秒；
    列表先渲染原文，中文译文到了就替换，用户不会卡在加载态。
    """
    ids = [article_id for article_id in payload.ids if article_id][:40]
    if not ids:
        return NewsTranslationBatchOut(items=[], pending=0)
    articles = []
    for article_id in ids:
        article = resolve_article(article_id)
        if article is not None:
            articles.append((article.id, article.title, article.raw_snippet or ""))
    ready, still_pending = translate_pending(articles, limit=8)
    return NewsTranslationBatchOut(
        items=[
            NewsTranslationItemOut(
                article_id=record.article_id,
                title_zh=record.title_zh,
                summary_zh=record.summary_zh,
                source=record.source,
                model=record.model,
                note=record.note,
            )
            for record in ready.values()
        ],
        pending=still_pending,
    )


@router.get("/{article_id}", response_model=NewsArticleOut)
def read_news_detail(article_id: str) -> NewsArticleOut:
    article = resolve_article(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="未找到该条新闻")
    return to_news_article_out(article)


@router.get("/{article_id}/detail", response_model=NewsDetailOut)
def read_news_detail_page(article_id: str, refresh: bool = Query(default=False)) -> NewsDetailOut:
    """站内详情页数据：中文翻译 + 原文正文 + 站内解读 + 内嵌能力。

    `refresh=true` 会绕过缓存重抓正文、重翻、重算解读（配置模型后用它刷新一次即可）。
    每一步失败都只降级不报错，字段里会写明原因。
    """
    article = resolve_article(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="未找到该条新闻")
    return NewsDetailOut(**build_article_detail(article, refresh=refresh))


@router.post("/{article_id}/content-translations", response_model=ContentChunkBatchOut)
def read_content_chunk_translations(
    article_id: str,
    payload: ContentChunkRequestIn,
) -> ContentChunkBatchOut:
    """正文分块翻译：前端滚动到未译段落时，按块号来取中文（每块落库缓存，下次不再翻）。

    一次最多 4 块：块太多用户要等太久，块太少滚动又会频繁请求。
    """
    article = resolve_article(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="未找到该条新闻")

    content = get_content(article.id) or fetch_content(
        article.id, article.url, source_name=article.source_name
    )
    if not content.ok or not content.text:
        return ContentChunkBatchOut(chunk_size=0, chunk_count=0, items=[])

    described = describe_content(article.id, content.text)
    if not payload.indices:
        return ContentChunkBatchOut(
            chunk_size=described["chunk_size"],
            chunk_count=described["chunk_count"],
            items=[],
        )

    records = translate_chunks(article.id, content.text, payload.indices)
    return ContentChunkBatchOut(
        chunk_size=described["chunk_size"],
        chunk_count=described["chunk_count"],
        items=[
            ContentChunkOut(
                index=record.chunk_index,
                text_zh=record.text_zh,
                source=record.source,
                model=record.model,
            )
            for record in records
        ],
    )
