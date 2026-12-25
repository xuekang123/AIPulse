"""详情页聚合服务：把「翻译 + 正文 + 解读 + 内嵌能力」组装成一个响应，供站内详情页一次拿全。

顺序刻意是「翻译 → 正文 → 解读」：解读要用到中文摘要与正文，翻译又要先有标题；
每一步都允许失败，失败只降级不抛错——详情页宁可少一块内容，也不能整页 500。
"""

from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.models.news_article import NewsArticle
from app.services.content.content_extraction_service import fetch_content
from app.services.insights.article_insight_service import build_insight
from app.services.media.media_embed_service import detect_media
from app.services.translation.content_chunk_service import (
    PREFETCH_CHUNKS,
    describe_content,
    translate_chunks,
)
from app.services.translation.translation_service import translate_article
from app.tools.google_news_link_tool import is_google_news_link, resolve_google_news_link

logger = get_logger(__name__)


def build_article_detail(article: NewsArticle, *, refresh: bool = False) -> dict:
    media = detect_media(article.url)
    # Google News 的中转链接要换成发布方真实地址：否则正文抓不到、原文窗口打开的也是跳转壳
    original_url = article.url
    if is_google_news_link(article.url):
        original_url = resolve_google_news_link(article.url) or article.url
        if original_url != article.url and media.kind == "web":
            media = detect_media(original_url)

    translation = translate_article(
        article.id,
        article.title,
        article.raw_snippet or article.ai_summary,
        force=refresh,
    )

    content_record = fetch_content(article.id, original_url, force=refresh)
    content_payload = {
        "ok": content_record.ok,
        "text": content_record.text,
        "chars": len(content_record.text),
        "note": content_record.note,
        "source": "page" if content_record.ok else "rss",
        # 解析过 Google News 中转链接后，这里给的是发布方真实地址；前端「打开原文」与内嵌窗口都用它
        "original_url": original_url,
        "is_aggregator_link": original_url != article.url,
        # 抓不到正文时退回 RSS 摘要，并说明这不是全文
        "fallback_text": "" if content_record.ok else (article.raw_snippet or ""),
    }

    translation_zh = translation.summary_zh or ""
    insight = build_insight(
        article,
        translation_zh=translation_zh,
        translation_note=translation.note,
        content_text=content_record.text,
        media_note=media.transcript_note or media.note,
        force=refresh,
    )

    # 正文按块翻译：首屏只顺带翻前 2 块，其余交给前端滚动时按需请求
    chunk_meta: dict = {"chunk_size": 0, "chunk_count": 0, "chunks": []}
    translated_chunks: list[dict] = []
    if content_record.ok and content_record.text:
        described = describe_content(article.id, content_record.text)
        chunk_meta = {
            "chunk_size": described["chunk_size"],
            "chunk_count": described["chunk_count"],
            "chunks": described["chunks"],
        }
        prefetch = list(range(min(PREFETCH_CHUNKS, described["chunk_count"])))
        records = translate_chunks(article.id, content_record.text, prefetch)
        translated_chunks = [
            {
                "index": record.chunk_index,
                "text_zh": record.text_zh,
                "source": record.source,
                "model": record.model,
            }
            for record in records
        ]

    first_chunk = next((item for item in translated_chunks if item["index"] == 0), None)
    content_translation = first_chunk["text_zh"] if first_chunk else ""
    content_translation_source = first_chunk["source"] if first_chunk else "none"
    content_translation_note = (
        f"正文按段翻译，首屏已译 {len(translated_chunks)}/{chunk_meta['chunk_count']} 段，"
        "向下滚动会自动继续翻"
        if chunk_meta["chunk_count"]
        else ""
    )

    return {
        "article": article.to_api_dict(),
        "translation": {
            "title_zh": translation.title_zh,
            "summary_zh": translation.summary_zh,
            "source": translation.source,
            "model": translation.model,
            "note": translation.note,
        },
        "content": {**content_payload, **chunk_meta},
        "content_translation": {
            "text_zh": content_translation,
            "chars": len(content_translation),
            "source": content_translation_source,
            "note": content_translation_note,
            # 已翻译的分块（前端先渲染这些，再按滚动位置要下一批）
            "chunks": translated_chunks,
        },
        "insight": {
            "mode": insight.mode,
            "model": insight.model,
            "summary_zh": insight.payload.get("summary_zh", ""),
            "background_zh": insight.payload.get("background_zh", ""),
            "key_points": insight.payload.get("key_points", []),
            "why_it_matters": insight.payload.get("why_it_matters", ""),
            "impact_zh": insight.payload.get("impact_zh", ""),
            "watch_items": insight.payload.get("watch_items", []),
            "entities": insight.payload.get("entities", {}),
            "note": insight.payload.get("note", ""),
        },
        "media": {
            "kind": media.kind,
            "provider": media.provider,
            "embed_url": media.embed_url,
            "can_embed": media.can_embed,
            "note": media.note,
            "transcript_supported": media.transcript_supported,
            "transcript_note": media.transcript_note,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
