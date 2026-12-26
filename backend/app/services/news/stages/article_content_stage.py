"""详情页阶段四：原文正文抽取 + 分块 + 首屏两块译文（最慢也最重的一块）。

拆出来的意义：正文要「出网抓页面」再「调模型翻两块」，即使有缓存也是几百毫秒到十几秒，
而它并不需要挡住标题、摘要、解读的展示。前端拿到这一阶段的数据才渲染译文阅读器，
之前只显示一块骨架，用户能立刻看到页面在干活。
"""

from app.domain.models.news_article import NewsArticle
from app.services.content.content_extraction_service import fetch_content
from app.services.translation.content_chunk_service import (
    PREFETCH_CHUNKS,
    describe_content,
    translate_chunks,
)


def build_content(article: NewsArticle, original_url: str, *, refresh: bool = False) -> dict:
    # 带上 source_name：站点用 WAF 拦住抓取时（如虎嗅），改从该站 RSS 全文取正文
    record = fetch_content(article.id, original_url, source_name=article.source_name, force=refresh)

    chunk_meta: dict = {"chunk_size": 0, "chunk_count": 0, "chunks": []}
    translated: list[dict] = []
    if record.ok and record.text:
        described = describe_content(article.id, record.text)
        chunk_meta = {
            "chunk_size": described["chunk_size"],
            "chunk_count": described["chunk_count"],
            "chunks": described["chunks"],
        }
        prefetch = list(range(min(PREFETCH_CHUNKS, described["chunk_count"])))
        records = translate_chunks(article.id, record.text, prefetch)
        translated = [
            {
                "index": item.chunk_index,
                "text_zh": item.text_zh,
                "source": item.source,
                "model": item.model,
            }
            for item in records
        ]

    first_chunk = next((item for item in translated if item["index"] == 0), None)
    content_payload = {
        "ok": record.ok,
        "text": record.text,
        "chars": len(record.text),
        "note": record.note,
        "source": record.source or ("page" if record.ok else "rss"),
        # 解析过 Google News 中转链接后，这里给的是发布方真实地址；前端「打开原文」与内嵌窗口都用它
        "original_url": original_url,
        "is_aggregator_link": original_url != article.url,
        # 抓不到正文时退回 RSS 摘要，并说明这不是全文
        "fallback_text": "" if record.ok else (article.raw_snippet or ""),
        **chunk_meta,
    }
    content_translation = {
        "text_zh": first_chunk["text_zh"] if first_chunk else "",
        "chars": len(first_chunk["text_zh"]) if first_chunk else 0,
        "source": first_chunk["source"] if first_chunk else "none",
        "note": (
            f"正文按段翻译，首屏已译 {len(translated)}/{chunk_meta['chunk_count']} 段，向下滚动会自动继续翻"
            if chunk_meta["chunk_count"]
            else ""
        ),
        "chunks": translated,
    }
    return {"content": content_payload, "content_translation": content_translation}
