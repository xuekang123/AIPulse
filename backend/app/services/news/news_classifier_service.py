"""新闻分类与质量闸门：规则覆盖全量（零成本、可解释），模型只负责写摘要。

三道闸门对应验收清单 D-03：
1. AI 相关性：以**标题**为准，摘要命中不再单独放行（避免「日本网络攻击」这类擦边稿混入）
2. 社区质量：HN 帖子要求热度和信息量，过滤情绪帖、「Show HN / I built」自荐帖
3. 访谈判定：来源是访谈渠道 **且** 标题具备访谈语义，才归「人事与访谈」，避免办公室开幕等公告被误标
"""

import html
import re
import uuid

from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.enums.ai_company import AiCompany
from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.domain.registry.ai_company_catalog import COMPANY_PROFILES
from app.domain.registry.news_category_catalog import CATEGORY_PROFILES, get_category_profile
from app.tools.raw_news_item import RawNewsItem

logger = get_logger(__name__)

_HIGH_SIGNAL_PATTERN = re.compile(
    r"announce|launch|release|unveil|breakthrough|exclusive|acquire|raises|发布|上线|推出|首发|独家|融资|收购",
    re.IGNORECASE,
)
# 标题层面的 AI 强信号：命中才算「AI 新闻」。公司别名另行判定，不依赖这里。
_AI_TITLE_PATTERN = re.compile(
    r"\bAI\b|\bA\.I\.|artificial intelligence|machine learning|deep learning|\bLLM\b|\bAGI\b|\bGPT\b|"
    r"大模型|人工智能|机器学习|深度学习|生成式|智能体|多模态|算力|神经网络|"
    r"transformer|diffusion|openai|chatgpt|anthropic|claude|gemini|deepseek|qwen|kimi|"
    r"llama|hugging ?face|gpt-|copilot|sora|\bmcp\b|文心|通义|豆包|智谱|海螺|mistral|grok",
    re.IGNORECASE,
)
# 访谈语义：有这些词才算「人物访谈」，而不是「公司公告」
_INTERVIEW_PATTERN = re.compile(
    r"interview|conversation|podcast|fireside|in conversation with|Q&A|talks? (about|with)|"
    r"sits down|joins the show|访谈|对话|专访|连线|圆桌",
    re.IGNORECASE,
)
# 社区低质信号：情绪帖、自荐帖、求职帖
_LOW_QUALITY_TITLE_PATTERN = re.compile(
    r"\bfuck\b|\bshit\b|show hn|ask hn|tell hn|\bI built\b|\bI made\b|\bmy \w+ app\b|"
    r"\bhiring\b|\bwho is hiring\b|\blooking for\b|吐槽|求助",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[。！？.!?])\s+")
_HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
# RSS 里常见的「不是正文」的固定话术：按短语删除，而不是整行匹配
# （整行匹配会误删「点击查看原文> 正文…」这种正文和样板粘在一行的情况）
_BOILERPLATE_PATTERN = re.compile(
    r"(点击查看原文|阅读原文|查看全文|关注我们|扫码关注|"
    r"Read more(?:…|\.\.\.)?|Continue reading(?:…|\.\.\.)?|"
    r"The post .{0,120}? appeared first on .{0,60}?\.?)",
    re.IGNORECASE,
)


def _strip_boilerplate(text: str) -> str:
    """去掉 HTML 标签、实体与「点击查看原文」这类样板句，只留正文。"""
    cleaned = html.unescape(_HTML_TAG_PATTERN.sub(" ", text or ""))
    cleaned = _BOILERPLATE_PATTERN.sub(" ", cleaned)
    pieces = [piece.strip(" >·|-—\t") for piece in re.split(r"[\r\n]+", cleaned)]
    text_out = " ".join(piece for piece in pieces if len(piece) > 8 or (piece and len(piece) <= 8 and piece[-1] in "。！？.!?"))
    # 剩下的不足 12 字基本是「TechCrunch」这类站点名残渣，没有信息量，直接留空
    return text_out if len(text_out) >= 12 else ""


def excerpt_of(text: str, limit: int = 240) -> str:
    """原文摘录：只作为「原文引用」展示，不再冒充 AI 摘要。"""
    cleaned = _strip_boilerplate(text)
    if not cleaned:
        return ""
    sentences = _SENTENCE_SPLIT_PATTERN.split(cleaned)
    excerpt = " ".join(sentences[:2]).strip()
    if len(excerpt) > limit:
        excerpt = excerpt[: limit - 3].rstrip() + "…"
    return excerpt


def detect_company_key(title: str, summary: str, company_hint: str | None) -> str:
    if company_hint and company_hint != AiCompany.OTHER:
        return company_hint

    haystack = f"{title} {summary}".lower()
    best_key, best_hits = AiCompany.OTHER, 0
    for profile in COMPANY_PROFILES:
        if profile.key == AiCompany.OTHER:
            continue
        hits = sum(1 for alias in profile.aliases if alias.lower() in haystack)
        if hits > best_hits:
            best_key, best_hits = profile.key, hits
    return best_key


def detect_categories(title: str, summary: str) -> list[NewsCategory]:
    title_text = title.lower()
    summary_text = summary.lower()
    scored: list[tuple[int, NewsCategory]] = []
    for profile in CATEGORY_PROFILES:
        title_hits = sum(1 for keyword in profile.keywords if keyword.lower() in title_text)
        summary_hits = sum(1 for keyword in profile.keywords if keyword.lower() in summary_text)
        score = title_hits * 2 + summary_hits
        if score:
            scored.append((score, profile.key))
    if not scored:
        return [NewsCategory.INDUSTRY_VIEW]
    scored.sort(key=lambda item: item[0], reverse=True)
    return [category for _, category in scored[:3]]


def score_importance(item: RawNewsItem, categories: list[NewsCategory], company_key: str) -> int:
    score = float(item.priority)
    if item.source_kind == SourceKind.INTERVIEW:
        score += 12
    if item.source_kind == SourceKind.OFFICIAL_BLOG:
        score += 8
    if NewsCategory.MODEL_RELEASE in categories or NewsCategory.FUNDING_BUSINESS in categories:
        score += 8
    if company_key in {
        AiCompany.OPENAI,
        AiCompany.ANTHROPIC,
        AiCompany.GOOGLE_DEEPMIND,
        AiCompany.DEEPSEEK,
        AiCompany.BYTEDANCE_DOUBAO,
    }:
        score += 4
    if _HIGH_SIGNAL_PATTERN.search(item.title):
        score += 5

    hours_old = max(0.0, (datetime.now(timezone.utc) - item.published_at).total_seconds() / 3600)
    score -= min(hours_old * 0.35, 18)
    return int(max(5, min(100, round(score))))


def is_quality_community_item(item: RawNewsItem) -> bool:
    """社区条目：过滤情绪帖、自荐帖，以及没有外链的纯讨论帖。"""
    if _LOW_QUALITY_TITLE_PATTERN.search(item.title):
        return False
    if not item.url.startswith("http") or "news.ycombinator.com/item" in item.url:
        return False
    return True


def is_ai_related(item: RawNewsItem, company_key: str) -> bool:
    """AI 相关性闸门：官方/研究源直接放行；媒体与社区必须标题命中。

    摘要命中不再单独放行——实测中这条放宽会让「日本网络攻击受害数」这类稿件混进日报。
    """
    if item.source_kind in {SourceKind.OFFICIAL_BLOG, SourceKind.RESEARCH}:
        return True
    if company_key != AiCompany.OTHER:
        return True
    if not _AI_TITLE_PATTERN.search(item.title):
        return False
    if item.source_kind == SourceKind.COMMUNITY and not is_quality_community_item(item):
        return False
    return True


def is_interview_like(item: RawNewsItem) -> bool:
    """来源是访谈渠道 + 标题具备访谈语义，才算「一手人物声音」。"""
    return bool(_INTERVIEW_PATTERN.search(item.title))


def build_news_article(item: RawNewsItem, company_key: str | None = None) -> NewsArticle:
    company_key = company_key or detect_company_key(item.title, item.summary, item.company_hint)
    categories = detect_categories(item.title, item.summary)
    if item.source_kind == SourceKind.INTERVIEW and is_interview_like(item):
        categories = [NewsCategory.PEOPLE_INTERVIEW] + [
            category for category in categories if category != NewsCategory.PEOPLE_INTERVIEW
        ]

    tags = [get_category_profile(category).label for category in categories[:2]]
    tags.extend(item.tags)
    tags.append(item.source_name)
    return NewsArticle(
        id=uuid.uuid4().hex,
        title=item.title,
        url=item.url,
        source_name=item.source_name,
        source_kind=item.source_kind,
        company_key=company_key,
        category=categories[0],
        published_at=item.published_at,
        raw_snippet=excerpt_of(item.summary),
        # 摘要由 news_summary_service 统一补充：没有模型就留空，绝不塞原文截断
        ai_summary="",
        summary_mode="excerpt",
        importance_score=score_importance(item, categories, company_key),
        tags=list(dict.fromkeys(tags))[:6],
        language=item.language,
    )
