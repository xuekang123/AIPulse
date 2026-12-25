"""日报叙述生成：模型可用时写「一句话头条 + 要点」，否则用**只陈述统计事实**的规则模板。

验收清单 D-09 的教训：模板里不能写「以 TypeScript 为主」这种未经统计的推断，
所有结论必须来自真实计数（语言取众数、条数取实际值）。
"""

import json
from collections import Counter
from dataclasses import dataclass, field

from app.core.logging_config import get_logger
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import TakeawayRef
from app.domain.models.github_repository import GithubRepository
from app.domain.models.news_article import NewsArticle
from app.domain.registry.ai_company_catalog import get_company_profile
from app.domain.registry.news_category_catalog import get_category_profile
from app.tools.llm_completion_tool import active_model_label, chat_completion, parse_json_block

logger = get_logger(__name__)

SYSTEM_PROMPT = (
    "你是 AI 行业日报主编，擅长把当天的一手信息压缩成可快速浏览的中文简报。"
    "只使用给定素材，不补充素材之外的事实，不夸大，不做投资建议，"
    "不臆测趋势；无法从素材得出的结论一律不写。"
)


@dataclass
class DigestNarrative:
    headline: str
    overview: str
    key_takeaways: list[str] = field(default_factory=list)
    # 每条要点对应哪条新闻 / 哪个仓库：前端据此给要点加上站内链接
    takeaway_refs: list[TakeawayRef] = field(default_factory=list)
    model_label: str = "rule-based"


def _top_news(news: list[NewsArticle], limit: int = 5) -> list[NewsArticle]:
    return sorted(news, key=lambda article: article.importance_score, reverse=True)[:limit]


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


def build_rule_based_narrative(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    news_window_hours: int = 24,
    interview_window_hours: int = 168,
    official_window_hours: int = 48,
) -> DigestNarrative:
    top_news = _top_news(news, 5)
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

    takeaways = [
        f"【{get_company_profile(article.company_key).display_name}·{get_category_profile(article.category).label}】"
        f"{_chinese_title(article)}"
        for article in top_news[:4]
    ]
    # 要点与来源条目一一对应：点要点能直接进站内详情页，而不是没处可点
    takeaway_refs = [
        TakeawayRef(
            index=index,
            kind="news",
            news_id=article.id,
            label=get_company_profile(article.company_key).display_name,
        )
        for index, article in enumerate(top_news[:4])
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
        takeaway_refs=takeaway_refs,
        model_label="rule-based",
    )


def _build_llm_prompt(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    news_window_hours: int,
) -> str:
    news_lines = [
        f"- [{get_company_profile(item.company_key).display_name} / "
        f"{get_category_profile(item.category).label} / 重要度 {item.importance_score}] "
        f"{item.title}（{item.source_name}）{('｜摘要：' + item.ai_summary) if item.ai_summary else ''}"
        for item in _top_news(news, 18)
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
        "以下是今天采集到的素材。请输出 JSON，字段为 headline（一句话中文头条，不超过 40 字）、"
        "overview（80~120 字中文总览）、takeaways（3~5 条中文要点，每条不超过 45 字）。"
        f"素材统计口径为近 {news_window_hours} 小时新闻。禁止写入素材里没有的数字或推断。\n\n"
        f"# AI 动态\n{chr(10).join(news_lines) or '- 今日无新增'}\n\n"
        f"# GitHub 今日涨星榜\n{chr(10).join(daily_lines) or '- 今日无数据'}\n\n"
        f"# GitHub 本周涨星榜\n{chr(10).join(weekly_lines) or '- 本周无数据'}"
    )


def compose_narrative(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    news_window_hours: int = 24,
    interview_window_hours: int = 168,
    official_window_hours: int = 48,
) -> DigestNarrative:
    raw = chat_completion(
        SYSTEM_PROMPT, _build_llm_prompt(news, github_daily, github_weekly, news_window_hours)
    )
    if raw:
        payload = parse_json_block(raw)
        if isinstance(payload, dict) and payload.get("headline"):
            return DigestNarrative(
                headline=str(payload["headline"]).strip(),
                overview=str(payload.get("overview", "")).strip(),
                key_takeaways=[str(item).strip() for item in payload.get("takeaways", [])][:5],
                model_label=active_model_label(),
            )
        logger.info("LLM narrative unparsable, using rule-based narrative")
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
            "takeaway_refs": [ref.model_dump() for ref in narrative.takeaway_refs],
            "model": narrative.model_label,
        },
        ensure_ascii=False,
    )
