"""标题与摘要的中文翻译：优先模型，其次公开机器翻译接口，两者都不可用时如实返回「未翻译」。

为什么要有机器翻译兜底：本项目在**没有配置任何 API Key** 的情况下也要能读中文，
否则英文站点的标题就只是英文原文，用户还得自己复制出去翻。机器翻译质量不如模型，
所以 `source` 字段会明确区分 `llm` / `machine` / `none`，前端按来源打不同徽章，
不会把机器翻译冒充成「AI 解读」。
"""

import re

import httpx

from app.core.logging_config import get_logger
from app.repositories.article_enrichment_repository import (
    TranslationRecord,
    get_translation,
    save_translation,
)
from app.tools.llm_completion_tool import (
    active_model_label,
    chat_completion,
    parse_json_block,
    resolve_llm_status,
)

logger = get_logger(__name__)

MYMEMORY_ENDPOINT = "https://api.mymemory.translated.net/get"
# 单次请求上限 500 字符，留出余量按句子切片
_CHUNK_LIMIT = 420
_MAX_CHUNKS = 4

_CJK_PATTERN = re.compile(r"[\u4e00-\u9fff]")
_LATIN_PATTERN = re.compile(r"[A-Za-z]{3,}")

TRANSLATE_SYSTEM_PROMPT = (
    "你是专业的科技媒体译者。把给定的英文标题与摘要翻译成简体中文："
    "术语保持业界通用译法（如 agent 译为智能体，benchmark 译为基准测试），"
    "公司名与产品名保留英文原名；不加评论、不补充原文没有的信息。"
    "只输出 JSON，字段为 title_zh 与 summary_zh。"
)


def needs_translation(text: str) -> bool:
    """含中文就不翻；纯英文（或拉丁字母为主）才需要翻译。"""
    if not text or not text.strip():
        return False
    if _CJK_PATTERN.search(text):
        return False
    return bool(_LATIN_PATTERN.search(text))


def _split_chunks(text: str, limit: int = _CHUNK_LIMIT) -> list[str]:
    """按句子边界切片，避免在单词/句子中间截断导致译文断裂。"""
    sentences = re.split(r"(?<=[.!?。！？])\s+", text.strip())
    chunks: list[str] = []
    buffer = ""
    for sentence in sentences:
        candidate = f"{buffer} {sentence}".strip() if buffer else sentence
        if len(candidate) <= limit:
            buffer = candidate
            continue
        if buffer:
            chunks.append(buffer)
        # 单句超长时硬切
        while len(sentence) > limit:
            chunks.append(sentence[:limit])
            sentence = sentence[limit:]
        buffer = sentence
    if buffer:
        chunks.append(buffer)
    return chunks


def machine_translate(text: str) -> tuple[str, str]:
    """公开接口兜底翻译。返回（译文，错误说明），失败时译文为空。"""
    if not text.strip():
        return "", ""
    chunks = _split_chunks(text)[:_MAX_CHUNKS]
    translated: list[str] = []
    try:
        with httpx.Client(timeout=12.0) as client:
            for chunk in chunks:
                response = client.get(
                    MYMEMORY_ENDPOINT,
                    params={"q": chunk, "langpair": "en|zh-CN"},
                )
                response.raise_for_status()
                payload = response.json()
                data = payload.get("responseData") or {}
                piece = (data.get("translatedText") or "").strip()
                if not piece:
                    return "", f"机器翻译无返回（{payload.get('responseStatus')}）"
                translated.append(piece)
    except Exception as error:  # noqa: BLE001 - 兜底失败不能让详情页 500
        logger.info("machine translation failed: %s", error)
        return "", f"机器翻译不可用（{type(error).__name__}）"
    note = ""
    if len(_split_chunks(text)) > _MAX_CHUNKS:
        note = f"仅翻译前 {_MAX_CHUNKS} 段（约 {_MAX_CHUNKS * _CHUNK_LIMIT} 字符）"
    return " ".join(translated), note


def _llm_translate(title: str, summary: str) -> tuple[str, str, str] | None:
    """模型翻译。返回（中文标题，中文摘要，说明），不可用或解析失败时返回 None。"""
    if not resolve_llm_status().available:
        return None
    user_prompt = (
        f"# 标题\n{title[:300]}\n\n# 摘要\n{summary[:1800] or '（无摘要，请只翻译标题，summary_zh 留空）'}"
    )
    raw = chat_completion(TRANSLATE_SYSTEM_PROMPT, user_prompt, temperature=0.2, max_tokens=900)
    payload = parse_json_block(raw)
    if isinstance(payload, dict) and payload.get("title_zh"):
        return (
            str(payload.get("title_zh", "")).strip(),
            str(payload.get("summary_zh", "")).strip(),
            "",
        )
    return None


def translate_article(
    article_id: str,
    title: str,
    summary: str,
    *,
    force: bool = False,
) -> TranslationRecord:
    """取翻译：命中缓存直接返回，否则按「模型 → 机器翻译 → 不翻译」的顺序尝试并落库。"""
    if not force:
        cached = get_translation(article_id)
        if cached and not cached.is_empty:
            return cached

    title_needs = needs_translation(title)
    summary_needs = needs_translation(summary)

    if not title_needs and not summary_needs:
        record = TranslationRecord(
            article_id=article_id,
            title_zh="",
            summary_zh="",
            source="none",
            model="",
            note="原文已是中文，无需翻译",
        )
        save_translation(record)
        return record

    # 1) 模型翻译
    llm_result = _llm_translate(title if title_needs else "", summary if summary_needs else "")
    if llm_result:
        title_zh, summary_zh, note = llm_result
        record = TranslationRecord(
            article_id=article_id,
            title_zh=title_zh,
            summary_zh=summary_zh,
            source="llm",
            model=active_model_label(),
            note=note,
        )
        save_translation(record)
        return record

    # 2) 机器翻译兜底
    title_zh, title_note = machine_translate(title) if title_needs else ("", "")
    summary_zh, summary_note = machine_translate(summary) if summary_needs else ("", "")
    if title_zh or summary_zh:
        notes = [note for note in (title_note, summary_note) if note]
        record = TranslationRecord(
            article_id=article_id,
            title_zh=title_zh,
            summary_zh=summary_zh,
            source="machine",
            model="mymemory",
            note="；".join(notes) or "机器翻译，仅供参考；配置模型后会改用模型翻译",
        )
        save_translation(record)
        return record

    # 3) 都不可用：不伪造译文
    record = TranslationRecord(
        article_id=article_id,
        title_zh="",
        summary_zh="",
        source="none",
        model="",
        note=f"暂无可用翻译通道（{title_note or summary_note or '未配置模型'}）",
    )
    save_translation(record)
    return record


CONTENT_TRANSLATE_PROMPT = (
    "你是专业的科技媒体译者。把给定的英文正文节选翻译成简体中文："
    "保留公司名、产品名、模型名与人名的英文原名，术语用业界通用译法；"
    "如果原文混有网页导航、订阅提示、版权声明等与文章无关的句子，直接跳过不译；"
    "只输出中文译文正文，不要标题、不要解释、不要 Markdown。"
)


def _llm_translate_long_text(text: str) -> str:
    """整段正文的模型翻译：输出纯文本译文，失败返回空串。"""
    if not resolve_llm_status().available:
        return ""
    raw = chat_completion(CONTENT_TRANSLATE_PROMPT, text, temperature=0.2, max_tokens=2200)
    cleaned = (raw or "").strip()
    # 模型偶尔会加「译文：」前缀或包一层引号，去掉以免污染正文
    for prefix in ("译文：", "译文:", "以下是译文：", "以下是译文:"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip()
    return cleaned


def translate_long_text(text: str, *, max_chars: int = 1500) -> tuple[str, str, str]:
    """正文节选翻译：模型优先、机器兜底，返回（译文，说明，来源 llm/machine/none）。

    只翻前 max_chars 个字符：整篇翻译既慢又容易超模型上下文，详情页给「够判断内容」的节选即可，
    页面上会明确写「节选」，不会让人误以为读到了全文译文。
    """
    excerpt = (text or "").strip()[:max_chars]
    if not excerpt:
        return "", "正文为空，无可翻译内容", "none"
    if not needs_translation(excerpt):
        return "", "正文已是中文，无需翻译", "none"

    llm_text = _llm_translate_long_text(excerpt)
    if llm_text:
        return llm_text, f"模型翻译节选（前 {len(excerpt)} 字符）", "llm"

    machine_text, note = machine_translate(excerpt)
    if machine_text:
        return machine_text, note or f"机器翻译节选（前 {len(excerpt)} 字符）", "machine"
    return "", note or "暂无可用翻译通道", "none"


def translate_pending(
    articles: list[tuple[str, str, str]],
    *,
    limit: int = 8,
) -> tuple[dict[str, TranslationRecord], int]:
    """列表页批量补译：本次最多新翻 `limit` 条，返回（已缓存/已翻好的译文, 仍未翻译条数）。

    为什么不一次翻完 43 条：翻译要出网/打模型，全量同步会卡住列表首屏。
    前端拿到响应先渲染已有译文，再串行补下一批（渐进增强，英文原文始终是兜底）。
    单批内部用 4 个线程并发，把一轮耗时从「条数 × 单条」压到 1/4。
    """
    from concurrent.futures import ThreadPoolExecutor

    from app.repositories.article_enrichment_repository import get_translations

    ids = [article_id for article_id, _, _ in articles]
    cached = get_translations(ids)
    ready = {
        article_id: record
        for article_id, record in cached.items()
        if record.title_zh or record.source == "none"
    }

    pending = [
        (article_id, title, summary)
        for article_id, title, summary in articles
        if article_id not in cached and needs_translation(title)
    ]
    batch = pending[:limit]
    if batch:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda item: translate_article(*item), batch))
        for record in results:
            ready[record.article_id] = record

    still_pending = max(0, len(pending) - limit)
    return ready, still_pending
