"""详情页阶段五：站内 AI 解读（概述 / 背景 / 关键点 / 为什么重要 / 影响面 / 后续观察）。

依赖翻译与正文：解读要用中文摘要做锚、用正文做依据，所以前端把它放在
「正文阶段完成之后」再请求（不是并行），这样不会重复抓页面、重复调翻译。
规则模式（未配置模型）结果很便宜，会立刻返回并如实标注「不是 AI 解读」。
"""

from app.domain.models.news_article import NewsArticle
from app.services.content.content_extraction_service import fetch_content
from app.services.insights.article_insight_service import build_insight as build_article_insight
from app.services.media.media_embed_service import detect_media
from app.services.translation.translation_service import translate_article


def build_insight(article: NewsArticle, original_url: str, *, refresh: bool = False) -> dict:
    translation = translate_article(
        article.id,
        article.title,
        article.raw_snippet or article.ai_summary,
        force=refresh,
    )
    content = fetch_content(article.id, original_url, source_name=article.source_name, force=refresh)
    media = detect_media(original_url)

    insight = build_article_insight(
        article,
        translation_zh=translation.summary_zh or "",
        translation_note=translation.note,
        content_text=content.text,
        media_note=media.transcript_note or media.note,
        force=refresh,
    )
    return {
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
    }
