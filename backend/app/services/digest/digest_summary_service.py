"""日报叙述生成：模型可用时写「一句话头条 + 值得关注的前几条（附理由）」，否则用**只陈述事实**的规则模板。

两条铁律（来自验收清单 D-09 与后续几轮迭代）：
1. 模板里不能写「以 TypeScript 为主」这种未经统计的推断，所有结论必须来自真实计数；
2. 「为什么值得关注」不能凭空编——模型模式由模型依据素材写，规则模式只给可核对的事实
   （重要度分数、今日名次、来源类型、发布距今多久），并在界面上标明这是规则排序。

v0.11：要点从「重要度前 4 条」升级为「值得关注的前 5 条 + 每条一句理由」，
并要求模型给出来源序号，前端据此挂站内详情页链接（不再出现「模型归纳、无处可点」）。
"""

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import TakeawayRef
from app.domain.models.github_repository import GithubRepository
from app.domain.models.news_article import NewsArticle
from app.domain.registry.ai_company_catalog import get_company_profile
from app.domain.registry.news_category_catalog import get_category_profile
from app.services.news.title_dedupe_service import pick_unique_articles
from app.tools.llm_completion_tool import active_model_label, chat_completion, parse_json_block

logger = get_logger(__name__)

SYSTEM_PROMPT = (
    "你是 AI 行业日报主编，擅长从当天的一手信息里挑出最值得关注的几条，并说清为什么值得看。"
    "只使用给定素材，不补充素材之外的事实，不夸大，不做投资建议，不臆测趋势；"
    "无法从素材得出的结论一律不写。"
)

# 素材条数上限：够模型挑 5 条，又不至于把提示词撑爆
TAKEAWAY_LIMIT = 5
MATERIAL_LIMIT = 18

SOURCE_KIND_LABELS = {
    SourceKind.OFFICIAL_BLOG: "官方一手",
    SourceKind.NEWS_MEDIA: "科技媒体",
    SourceKind.INTERVIEW: "人物访谈",
    SourceKind.RESEARCH: "研究论文",
    SourceKind.COMMUNITY: "社区讨论",
    SourceKind.SOCIAL: "社交平台",
}


@dataclass
class DigestNarrative:
    headline: str
    overview: str
    key_takeaways: list[str] = field(default_factory=list)
    # 与 key_takeaways 一一对应的「为什么值得关注」
    takeaway_reasons: list[str] = field(default_factory=list)
    # 每条要点对应哪条新闻 / 哪个仓库：前端据此给要点加上站内链接
    takeaway_refs: list[TakeawayRef] = field(default_factory=list)
    # llm = 模型排序并写理由；rule = 按重要度规则排序（界面要标明）
    rank_mode: str = "rule"
    model_label: str = "rule-based"


def _top_news(news: list[NewsArticle], limit: int = 5) -> list[NewsArticle]:
    """按重要度排序并合并重复报道：同一事件只留分数最高那条。"""
    ranked = sorted(news, key=lambda article: article.importance_score, reverse=True)
    return pick_unique_articles(ranked, limit)


def _chinese_title(article: NewsArticle) -> str:
    """取中文标题：优先已有译文缓存，没有就现翻一次并落缓存（列表页随后也能直接复用）。

    翻译失败不影响日报生成——退回原标题，绝不编造中文标题。
    """
    from app.services.translation.translation_service import translate_article

    try:
        record = translate_article(article.id, article.title, article.raw_snippet or "")
        if record.title_zh:
            return record.title_zh
    except Exception as error:  # noqa: BLE001 - 日报不能因为翻译失败整份生不出来
        logger.info("digest title translation skipped for %s: %s", article.id, error)
    return article.title


def _language_summary(github_daily: list[GithubRepository]) -> tuple[str, int, int]:
    """返回（众数语言，该语言项目数，有效样本数），样本不足时如实说「样本不足」。"""
    languages = [repo.language for repo in github_daily if repo.language]
    if not languages:
        return "", 0, 0
    language, count = Counter(languages).most_common(1)[0]
    return language, count, len(languages)


def _age_text(article: NewsArticle) -> str:
    if article.published_at is None:
        return "发布时间未知"
    moment = article.published_at
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    hours = (datetime.now(timezone.utc) - moment).total_seconds() / 3600
    if hours < 1:
        return "1 小时内发布"
    if hours < 24:
        return f"{int(hours)} 小时前发布"
    return f"{int(hours // 24)} 天前发布"


def _rule_reason(article: NewsArticle, rank: int) -> str:
    """规则理由只写可核对的事实：分数、名次、来源类型、时间、机构与分类。

    不写「这件事意味着……」这类需要判断的句子——没有模型时那样写就是编。
    """
    kind = SOURCE_KIND_LABELS.get(article.source_kind, "其他来源")
    company = get_company_profile(article.company_key).display_name
    category = get_category_profile(article.category).label
    return f"重要度 {article.importance_score} 分（今日第 {rank}）· {kind} · {company}/{category} · {_age_text(article)}"


def build_rule_based_narrative(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    news_window_hours: int = 24,
    interview_window_hours: int = 168,
    official_window_hours: int = 48,
) -> DigestNarrative:
    top_news = _top_news(news, TAKEAWAY_LIMIT)
    daily_leader = github_daily[0] if github_daily else None
    weekly_leader = github_weekly[0] if github_weekly else None

    if top_news:
        lead = f"{get_company_profile(top_news[0].company_key).display_name}领衔{get_category_profile(top_news[0].category).label}"
    else:
        lead = "今日暂无可用动态"
    headline = lead + (f"；GitHub 今日 {daily_leader.full_name} 涨星 {daily_leader.stars_gained}" if daily_leader else "")

    official_count = sum(1 for item in news if item.source_kind == SourceKind.OFFICIAL_BLOG)
    interview_count = sum(1 for item in news if item.source_kind == SourceKind.INTERVIEW)
    company_count = len({item.company_key for item in news if item.company_key != "other"})

    overview_parts = [
        f"近 {news_window_hours} 小时收录 {len(news)} 条 AI 动态（覆盖 {company_count} 家机构）",
        f"其中官方一手 {official_count} 条（官方博客回溯 {official_window_hours} 小时）、"
        f"人物访谈与一手声音 {interview_count} 条（回溯 {interview_window_hours // 24} 天）",
    ]
    if daily_leader and weekly_leader:
        overview_parts.append(
            f"GitHub 侧今日冠军 {daily_leader.full_name}（+{daily_leader.stars_gained} star），"
            f"本周累计冠军 {weekly_leader.full_name}（+{weekly_leader.stars_gained} star）"
        )
    overview = "，".join(overview_parts) + "。"

    # 前 4 条给资讯（按重要度），第 5 条留给当日最猛的仓库——两类信息用户都要看
    news_slots = top_news[: max(TAKEAWAY_LIMIT - 1, 0)] if daily_leader else top_news[:TAKEAWAY_LIMIT]
    takeaways = [
        f"【{get_company_profile(article.company_key).display_name}·{get_category_profile(article.category).label}】"
        f"{_chinese_title(article)}"
        for article in news_slots
    ]
    reasons = [_rule_reason(article, index + 1) for index, article in enumerate(news_slots)]
    # 要点与来源条目一一对应：点要点能直接进站内详情页，而不是没处可点
    takeaway_refs = [
        TakeawayRef(
            index=index,
            kind="news",
            news_id=article.id,
            label=get_company_profile(article.company_key).display_name,
        )
        for index, article in enumerate(news_slots)
    ]

    if daily_leader:
        language, count, total = _language_summary(github_daily)
        if language and total >= 5:
            language_line = f"GitHub 今日榜 {total} 个仓库中 {count} 个是 {language} 项目"
        else:
            language_line = "GitHub 今日榜语言样本不足，不做语言分布结论"
        takeaways.append(
            f"{language_line}；{daily_leader.full_name} 单日涨星 {daily_leader.stars_gained}，当前总星 {daily_leader.stars:,}"
        )
        weekly_entry = next((repo for repo in github_weekly if repo.full_name == daily_leader.full_name), None)
        weekly_text = (
            f"，本周榜第 {weekly_entry.rank}（+{weekly_entry.stars_gained} star）" if weekly_entry else ""
        )
        reasons.append(
            f"今日涨星榜第 {daily_leader.rank or 1}，单日 +{daily_leader.stars_gained} star"
            f"（{daily_leader.language or '语言未知'}）{weekly_text}"
        )
        takeaway_refs.append(
            TakeawayRef(
                index=len(takeaways) - 1,
                kind="github",
                repo_full_name=daily_leader.full_name,
                label=daily_leader.full_name,
            )
        )
    return DigestNarrative(
        headline=headline,
        overview=overview,
        key_takeaways=takeaways,
        takeaway_reasons=reasons,
        takeaway_refs=takeaway_refs,
        rank_mode="rule",
        model_label="rule-based",
    )


def _material_news(news: list[NewsArticle]) -> list[NewsArticle]:
    return _top_news(news, MATERIAL_LIMIT)


def _build_llm_prompt(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    news_window_hours: int,
) -> str:
    # 编号给模型认：它返回 news_index，后端据此把要点挂回站内详情页
    news_lines = [
        f"[{index}] {get_company_profile(item.company_key).display_name} / "
        f"{get_category_profile(item.category).label} / 重要度 {item.importance_score} / "
        f"{SOURCE_KIND_LABELS.get(item.source_kind, '其他来源')} / {_age_text(item)}｜{item.title}"
        f"{('｜摘要：' + item.ai_summary) if item.ai_summary else ''}"
        for index, item in enumerate(_material_news(news), start=1)
    ]
    daily_lines = [
        f"- {repo.full_name}：今日 +{repo.stars_gained} star，总星 {repo.stars}，{repo.language or '未知语言'}"
        for repo in github_daily[:8]
    ]
    weekly_lines = [
        f"- {repo.full_name}：本周 +{repo.stars_gained} star，总星 {repo.stars}"
        for repo in github_weekly[:8]
    ]
    return (
        "以下是今天采集到的素材。请输出 JSON，字段为："
        "headline（一句话中文头条，不超过 40 字）、overview（80~120 字中文总览，只陈述素材里的统计）、"
        f"takeaways（{TAKEAWAY_LIMIT} 条**按「今天最值得关注」从高到低排序**的数组，每条是对象："
        "text（不超过 45 字的中文要点）、why（20~45 字说清为什么值得关注：影响谁、改变了什么、"
        "为什么比其它条更重要；只能基于素材里的信息，不要复述标题）、"
        "news_index（这条素材的编号数字，来自下面 [n] 列表；若这条讲的是 GitHub 仓库则填 0））。"
        f"素材统计口径为近 {news_window_hours} 小时新闻。禁止写入素材里没有的数字或推断。\n\n"
        f"# AI 动态\n{chr(10).join(news_lines) or '- 今日无新增'}\n\n"
        f"# GitHub 今日涨星榜\n{chr(10).join(daily_lines) or '- 今日无数据'}\n\n"
        f"# GitHub 本周涨星榜\n{chr(10).join(weekly_lines) or '- 本周无数据'}"
    )


def _refs_from_indexes(
    items: list[dict],
    materials: list[NewsArticle],
    github_daily: list[GithubRepository],
) -> list[TakeawayRef]:
    """把模型给的 news_index 还原成站内链接；index=0 或越界时退回领衔仓库 / 不给链接。"""
    leader = github_daily[0] if github_daily else None
    refs: list[TakeawayRef] = []
    for index, item in enumerate(items):
        raw_index = item.get("news_index")
        try:
            number = int(raw_index) if raw_index is not None else 0
        except (TypeError, ValueError):
            number = 0
        if 1 <= number <= len(materials):
            article = materials[number - 1]
            refs.append(
                TakeawayRef(
                    index=index,
                    kind="news",
                    news_id=article.id,
                    label=get_company_profile(article.company_key).display_name,
                )
            )
        elif leader is not None:
            refs.append(TakeawayRef(index=index, kind="github", repo_full_name=leader.full_name, label=leader.full_name))
    return refs


def _normalize_takeaways(payload: dict) -> list[dict]:
    """兼容模型把 takeaways 写成字符串数组（旧提示词的格式）的情况。"""
    raw = payload.get("takeaways")
    if not isinstance(raw, list):
        return []
    items: list[dict] = []
    for entry in raw[:TAKEAWAY_LIMIT]:
        if isinstance(entry, dict) and str(entry.get("text", "")).strip():
            items.append(
                {
                    "text": str(entry["text"]).strip(),
                    "why": str(entry.get("why", "")).strip(),
                    "news_index": entry.get("news_index"),
                }
            )
        elif isinstance(entry, str) and entry.strip():
            items.append({"text": entry.strip(), "why": "", "news_index": None})
    return items


def compose_narrative(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    news_window_hours: int = 24,
    interview_window_hours: int = 168,
    official_window_hours: int = 48,
) -> DigestNarrative:
    materials = _material_news(news)
    prompt = _build_llm_prompt(news, github_daily, github_weekly, news_window_hours)
    # 要点从字符串升级成 {text, why, news_index} 后输出更长，推理型模型还会先花预算思考；
    # 首轮 2600 tokens 偶尔仍被截断（JSON 半截 → 解析失败），被截断时直接加倍预算重试一次。
    for budget in (2600, 3800):
        raw = chat_completion(SYSTEM_PROMPT, prompt, max_tokens=budget)
        payload = parse_json_block(raw) if raw else None
        if isinstance(payload, dict) and payload.get("headline"):
            items = _normalize_takeaways(payload)
            if not items:
                logger.info("LLM narrative has no takeaways, falling back to rule-based")
                break
            return DigestNarrative(
                headline=str(payload["headline"]).strip(),
                overview=str(payload.get("overview", "")).strip(),
                key_takeaways=[item["text"] for item in items],
                takeaway_reasons=[item["why"] for item in items],
                takeaway_refs=_refs_from_indexes(items, materials, github_daily),
                rank_mode="llm",
                model_label=active_model_label(),
            )
        logger.info(
            "LLM narrative unparsable (budget=%d, raw_len=%d), retrying with larger budget",
            budget,
            len(raw or ""),
        )
    logger.info("LLM narrative unavailable, using rule-based narrative")
    return build_rule_based_narrative(
        news,
        github_daily,
        github_weekly,
        news_window_hours,
        interview_window_hours,
        official_window_hours,
    )


def narrative_to_json(narrative: DigestNarrative) -> str:
    return json.dumps(
        {
            "headline": narrative.headline,
            "overview": narrative.overview,
            "key_takeaways": narrative.key_takeaways,
            "takeaway_reasons": narrative.takeaway_reasons,
            "takeaway_refs": [ref.model_dump() for ref in narrative.takeaway_refs],
            "rank_mode": narrative.rank_mode,
            "model": narrative.model_label,
        },
        ensure_ascii=False,
    )
