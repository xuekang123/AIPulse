"""正文分块与按需翻译：前端滚到哪、就翻到哪，译文逐段落库缓存。

为什么要分块而不是一次翻全文：
- 整篇 1.5 万字对模型是一次超长请求，慢且容易被截断；
- 用户通常只读前几段，把全文都翻了是浪费；
- 分块后每块都能单独缓存，下次打开同一篇直接命中，滚动时只补「还没翻过的段」。
"""

import hashlib
from concurrent.futures import ThreadPoolExecutor

from app.core.logging_config import get_logger
from app.repositories.article_enrichment_repository import (
    ContentChunkRecord,
    get_content_chunks,
    save_content_chunk,
)
from app.tools.llm_completion_tool import active_model_label
from app.services.translation.translation_service import needs_translation, translate_long_text

logger = get_logger(__name__)

#: 每块多少字符。900 字大约 1~2 段，块太碎会让请求次数变多，太大又会拖慢首屏
CHUNK_SIZE = 900
#: 单次请求最多翻几块：再多用户就要等太久
MAX_CHUNKS_PER_REQUEST = 4
#: 详情页首屏顺带翻好的块数
PREFETCH_CHUNKS = 2


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def split_content(text: str, size: int = CHUNK_SIZE) -> list[str]:
    """按段落切块：优先在段落边界断开，单段超长才硬切，保证不把句子切碎。"""
    paragraphs = [item.strip() for item in text.split("\n\n") if item.strip()]
    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        while len(paragraph) > size:
            # 超长段落：尽量找到句末再切，找不到就按长度硬切
            cut = paragraph.rfind(". ", 0, size)
            cut = cut + 1 if cut > size * 0.5 else size
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        if not paragraph:
            continue
        if len(buffer) + len(paragraph) + 2 <= size:
            buffer = f"{buffer}\n\n{paragraph}".strip()
        else:
            if buffer:
                chunks.append(buffer)
            buffer = paragraph
    if buffer:
        chunks.append(buffer)
    return chunks


def describe_content(article_id: str, text: str) -> dict:
    """给详情页用的段落（块）元数据 + 已缓存译文，纯读库不出网。"""
    chunks = split_content(text)
    digest = content_hash(text)
    cached = get_content_chunks(article_id, digest) if chunks else {}
    return {
        "chunk_size": CHUNK_SIZE,
        "chunk_count": len(chunks),
        "chunks": chunks,
        "cached": cached,
        "text_hash": digest,
    }


def _translate_one(article_id: str, index: int, chunk: str, digest: str) -> ContentChunkRecord:
    if not needs_translation(chunk):
        record = ContentChunkRecord(
            article_id=article_id,
            chunk_index=index,
            text_hash=digest,
            text_zh=chunk,
            source="none",
            model="",
        )
        save_content_chunk(record)
        return record

    text_zh, note, source = translate_long_text(chunk, max_chars=CHUNK_SIZE)
    record = ContentChunkRecord(
        article_id=article_id,
        chunk_index=index,
        text_hash=digest,
        text_zh=text_zh,
        source=source or "none",
        model=active_model_label() if source == "llm" else "",
    )
    save_content_chunk(record)
    if not text_zh:
        logger.info("chunk %d of %s not translated: %s", index, article_id, note)
    return record


def translate_chunks(article_id: str, text: str, indices: list[int]) -> list[ContentChunkRecord]:
    """翻指定块（最多 MAX_CHUNKS_PER_REQUEST）：已缓存的直接返回，未缓存的现翻并落库。

    并发 2 条：再多会撞上模型服务限流，而且用户其实只等得到眼前这几段。
    """
    chunks = split_content(text)
    digest = content_hash(text)
    cached = get_content_chunks(article_id, digest)

    wanted = [index for index in dict.fromkeys(indices) if 0 <= index < len(chunks)]
    results: list[ContentChunkRecord] = []
    pending: list[tuple[int, str]] = []
    for index in wanted[:MAX_CHUNKS_PER_REQUEST]:
        record = cached.get(index)
        if record and record.text_zh:
            results.append(record)
        else:
            pending.append((index, chunks[index]))

    if pending:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(_translate_one, article_id, index, chunk, digest)
                for index, chunk in pending
            ]
            results.extend(future.result() for future in futures)

    results.sort(key=lambda item: item.chunk_index)
    return results
