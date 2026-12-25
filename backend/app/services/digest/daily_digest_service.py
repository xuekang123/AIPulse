"""日报装配与读取：把各节点产出拼成一份可直接给前端渲染的 DailyDigest，并落库。"""

from collections import Counter
from datetime import date, datetime, timezone

from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.domain.enums.source_kind import SourceKind
from app.domain.models.daily_digest import DailyDigest, DigestStats, SourceStatus
from app.domain.models.github_repository import GithubRepository
from app.domain.models.news_article import NewsArticle
from app.repositories import daily_digest_repository
from app.services.digest.digest_summary_service import compose_narrative

logger = get_logger(__name__)


def build_stats(news: list[NewsArticle], github_daily: list[GithubRepository]) -> DigestStats:
    company_counts = Counter(article.company_key for article in news)
    category_counts = Counter(article.category for article in news)
    source_kinds = Counter(article.source_kind for article in news)
    return DigestStats(
        total_news=len(news),
        total_repositories=len(github_daily),
        company_counts=dict(company_counts.most_common()),
        category_counts=dict(category_counts.most_common()),
        source_kinds=dict(source_kinds.most_common()),
        interview_count=sum(1 for article in news if article.source_kind == SourceKind.INTERVIEW),
        fallback_item_count=sum(1 for article in news if article.is_stale_snapshot),
    )


def assemble_digest(
    news: list[NewsArticle],
    github_daily: list[GithubRepository],
    github_weekly: list[GithubRepository],
    source_statuses: list[SourceStatus],
    agent_trace: list[str],
    summary_mode: str = "excerpt",
    summary_llm_count: int = 0,
) -> DailyDigest:
    settings = get_settings()
    narrative = compose_narrative(
        news,
        github_daily,
        github_weekly,
        news_window_hours=settings.news_lookback_hours,
        interview_window_hours=settings.interview_lookback_hours,
        official_window_hours=settings.official_lookback_hours,
    )
    digest = DailyDigest(
        digest_date=datetime.now(timezone.utc).astimezone().date(),
        generated_at=datetime.now(timezone.utc),
        headline=narrative.headline,
        overview=narrative.overview,
        key_takeaways=narrative.key_takeaways,
        takeaway_reasons=narrative.takeaway_reasons,
        takeaway_rank_mode=narrative.rank_mode,
        takeaway_refs=narrative.takeaway_refs,
        news=news,
        github_daily=github_daily,
        github_weekly=github_weekly,
        stats=build_stats(news, github_daily),
        source_statuses=source_statuses,
        agent_trace=agent_trace,
        llm_model=narrative.model_label,
        summary_mode=summary_mode,
        summary_llm_count=summary_llm_count,
        news_window_hours=settings.news_lookback_hours,
        interview_window_hours=settings.interview_lookback_hours,
        official_window_hours=settings.official_lookback_hours,
    )
    daily_digest_repository.save_digest(digest)
    logger.info(
        "digest saved: %s (%d news, %d repos, summary=%s)",
        digest.digest_date,
        len(news),
        len(github_daily),
        summary_mode,
    )
    return digest


def load_latest_digest() -> DailyDigest | None:
    return daily_digest_repository.get_latest_digest()


def load_digest_by_date(digest_date: date) -> DailyDigest | None:
    return daily_digest_repository.get_digest_by_date(digest_date)


def list_available_dates(limit: int = 30) -> list[str]:
    return daily_digest_repository.list_digest_dates(limit)
