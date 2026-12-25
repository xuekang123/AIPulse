"""站内解读：模型可用时生成「讲了什么 / 关键点 / 为什么重要」，否则给出如实标注的结构化速读。

红线（延续 v0.2 的诚实降级）：规则模式只做**抽取**——实体、数字、时间、来源、分类，
不产出任何「影响判断」；`why_it_matters` 留空并写明原因，绝不拿模板句假装模型解读。
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.models.news_article import NewsArticle
from app.domain.registry.ai_company_catalog import get_company_profile
from app.domain.registry.news_category_catalog import get_category_profile
from app.repositories.article_enrichment_repository import (
    InsightRecord,
    get_insight,
    save_insight,
)
from app.tools.llm_completion_tool import (
    active_model_label,
    chat_completion,
    last_completion_error,
    parse_json_block,
    resolve_llm_status,
)

logger = get_logger(__name__)

INSIGHT_SYSTEM_PROMPT = (
    "你是资深 AI 行业分析师，为中文读者深度解读单条资讯。硬规则："
    "只依据给定的标题、摘要与正文片段，不引入外部事实，不臆测股价或市场反应，不做投资建议；"
    "任何原文没有的信息一律写「原文未提及」，不要用常识补全数字与时间。"
    "输出严格 JSON（不要代码块以外的解释），字段："
    "summary_zh（120~220 字中文概述，讲清发生了什么）、"
    "background_zh（60~120 字背景：这件事建立在什么之上）、"
    "key_points（4~7 条中文要点，每条不超过 60 字，尽量带具体型号/数字）、"
    "why_it_matters（1~2 句，说明对 AI 行业或开发者的影响，必须能从原文推出）、"
    "impact_zh（60~120 字，说明谁受影响、影响路径是什么）、"
    "watch_items（2~4 条后续观察点，每条不超过 40 字）、"
    "entities（companies/products/numbers 三个字符串数组）。"
)

_NUMBER_PATTERN = re.compile(
    r"(\$|€|£)?\d[\d,\.]*\s?(%|billion|million|bn|mn|B|M|K|star|stars|条|亿|万|倍|x)?",
    re.IGNORECASE,
)
_CAPITALIZED = re.compile(r"\b([A-Z][A-Za-z0-9\-\.]{2,}(?:\s+[A-Z][A-Za-z0-9\-\.]{1,})?)\b")

_STOPWORDS = {
    "The",
    "This",
    "That",
    "These",
    "Those",
    "And",
    "But",
    "For",
    "With",
    "From",
    "When",
    "What",
    "Why",
    "How",
    "New",
    "Now",
    "Its",
    "Our",
    "You",
    "Your",
    "They",
    "Their",
    "After",
    "Before",
    "More",
    "Most",
    "Some",
    "Such",
    "Then",
    "Than",
    "Here",
    "There",
    "While",
    "About",
    "Into",
    "Over",
    "Under",
}


@dataclass
class InsightResult:
    mode: str = "rule"  # llm | rule
    payload: dict = field(default_factory=dict)
    model: str = "rule-based"


def extract_entities(text: str, limit: int = 8) -> dict:
    """从英文正文里抽公司名、产品名与数字型事实（纯规则，可解释）。"""
    numbers: list[str] = []
    for match in _NUMBER_PATTERN.finditer(text):
        token = match.group(0).strip()
        if len(token) <= 1:
            continue
        # 只要带单位或货币的数字，避免把年份、序号也塞进来
        if match.group(1) or match.group(2):
            if token not in numbers:
                numbers.append(token)
        if len(numbers) >= limit:
            break

    products: list[str] = []
    for match in _CAPITALIZED.finditer(text):
        token = match.group(1).strip()
        if token in _STOPWORDS or len(token) < 3:
            continue
        if token not in products:
            products.append(token)
        if len(products) >= limit:
            break

    companies: list[str] = []
    lower = text.lower()
    for keyword, label in (
        ("openai", "OpenAI"),
        ("anthropic", "Anthropic"),
        ("google", "Google"),
        ("deepmind", "Google DeepMind"),
        ("meta", "Meta"),
        ("microsoft", "Microsoft"),
        ("nvidia", "NVIDIA"),
        ("hugging face", "Hugging Face"),
        ("mistral", "Mistral AI"),
        ("deepseek", "DeepSeek"),
        ("alibaba", "阿里巴巴"),
        ("bytedance", "字节跳动"),
        ("minimax", "MiniMax"),
        ("moonshot", "月之暗面"),
        ("xai", "xAI"),
        ("perplexity", "Perplexity"),
    ):
        if keyword in lower and label not in companies:
            companies.append(label)
    return {"companies": companies, "products": products, "numbers": numbers}


def _rule_insight(article: NewsArticle, translation_note: str, content_text: str, translation_zh: str) -> dict:
    company = get_company_profile(article.company_key).display_name
    category = get_category_profile(article.category).label
    published = article.published_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    source_text = f"{article.title}。{article.raw_snippet}。{content_text[:1500]}"
    entities = extract_entities(source_text)

    key_points = [
        f"机构与分类：{company} · {category}",
        f"来源与时间：{article.source_name}（{article.source_kind}），发布于 {published}",
        f"重要度评分 {article.importance_score}/100（由来源权重、时效与关键词计算，不是模型判断）",
    ]
    if entities["numbers"]:
        key_points.append("原文出现的数字型事实：" + "、".join(entities["numbers"][:5]))
    if entities["products"]:
        key_points.append("原文提及的专有名词：" + "、".join(entities["products"][:6]))
    if translation_zh:
        key_points.append("中文摘要见上方「机器翻译 / 模型翻译」区块")

    return {
        "summary_zh": translation_zh,
        "background_zh": "",
        "key_points": key_points[:6],
        "why_it_matters": "",
        "impact_zh": "",
        "watch_items": [],
        "entities": entities,
        "mode": "rule",
        "note": (
            "未启用模型：以上是结构化速读（机构、分类、来源、数字与专有名词由规则抽取），"
            "不是 AI 解读。配置模型后这里会给出行文概述、关键点与「为什么重要」。"
            + (f"（{translation_note}）" if translation_note else "")
        ),
    }


def _llm_insight(
    article: NewsArticle,
    translation_zh: str,
    content_text: str,
    media_note: str,
) -> dict | None:
    if not resolve_llm_status().available:
        return None
    material = (
        f"# 元数据\n标题：{article.title}\n来源：{article.source_name}（{article.source_kind}）\n"
        f"机构：{get_company_profile(article.company_key).display_name}\n"
        f"分类：{get_category_profile(article.category).label}\n"
        f"发布：{article.published_at.isoformat()}\n"
        f"已有中文摘要：{translation_zh or '（无）'}\n"
        f"音视频说明：{media_note or '（非音视频）'}\n\n"
        f"# RSS 摘要\n{article.raw_snippet[:1200] or '（无）'}\n\n"
        f"# 正文片段\n{content_text[:4000] or '（未抓到正文，只能依据标题与摘要，请在措辞上更保守）'}"
    )
    # 预算必须留足：推理型模型会先花掉一部分在推理上，1600 以下实测会返回空正文
    raw = chat_completion(INSIGHT_SYSTEM_PROMPT, material, temperature=0.3, max_tokens=2600)
    payload = parse_json_block(raw)
    if not isinstance(payload, dict):
        if raw:
            logger.info("insight JSON unparsable, length=%d", len(raw))
        return None
    if not payload.get("summary_zh") and not payload.get("key_points"):
        return None
    return {
        "summary_zh": str(payload.get("summary_zh", "")).strip(),
        "background_zh": str(payload.get("background_zh", "")).strip(),
        "key_points": [str(item).strip() for item in payload.get("key_points", []) if str(item).strip()][:8],
        "why_it_matters": str(payload.get("why_it_matters", "")).strip(),
        "impact_zh": str(payload.get("impact_zh", "")).strip(),
        "watch_items": [str(item).strip() for item in payload.get("watch_items", []) if str(item).strip()][:4],
        "entities": payload.get("entities") if isinstance(payload.get("entities"), dict) else {},
        "mode": "llm",
        "note": "",
    }


def build_insight(
    article: NewsArticle,
    *,
    translation_zh: str = "",
    translation_note: str = "",
    content_text: str = "",
    media_note: str = "",
    force: bool = False,
) -> InsightResult:
    """取解读：模型解读可以长期缓存；规则速览只是「当时没有模型」的临时结果，模型可用时必须重算。

    这个区别很关键：v0.4 早期把规则结果也当最终结果缓存，用户配好 key 后再打开同一篇，
    仍然看到「未启用模型：以上是结构化速读」，看起来像配置没生效。
    """
    if not force:
        cached = get_insight(article.id)
        if cached and cached.payload and cached.mode == "llm":
            return InsightResult(mode=cached.mode, payload=cached.payload, model=cached.model)

    payload = _llm_insight(article, translation_zh, content_text, media_note)
    if payload:
        record = InsightRecord(
            article_id=article.id,
            mode="llm",
            payload=payload,
            model=active_model_label(),
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        save_insight(record)
        return InsightResult(mode="llm", payload=payload, model=record.model)

    payload = _rule_insight(article, translation_note, content_text, translation_zh)
    if resolve_llm_status().available:
        # 模型在，但这次没产出可用解读：把真实原因写出来，别让用户以为「没配模型」
        reason = last_completion_error() or "模型没有返回可解析的 JSON"
        payload["note"] = (
            "已配置模型，但这次解读没有生成成功（"
            + reason
            + "）；下面是规则抽取的结构化速览，不是 AI 解读。可以点右上角「重新解读」再试一次。"
        )
    record = InsightRecord(
        article_id=article.id,
        mode="rule",
        payload=payload,
        model="rule-based",
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    save_insight(record)
    return InsightResult(mode="rule", payload=payload, model="rule-based")
