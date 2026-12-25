"""日报领域模型 → API 模型，并标注数据是否为当天新鲜数据。"""

from datetime import datetime, timezone

from app.api.mappers.github_mapper import to_github_repository_out
from app.api.mappers.news_mapper import to_news_article_out
from app.api.schemas.digest_schemas import DailyDigestOut
from app.domain.models.daily_digest import DailyDigest


def to_daily_digest_out(digest: DailyDigest) -> DailyDigestOut:
    today = datetime.now(timezone.utc).astimezone().date()
    return DailyDigestOut(
        digest_date=digest.digest_date,
        generated_at=digest.generated_at,
        headline=digest.headline,
        overview=digest.overview,
        key_takeaways=digest.key_takeaways,
        takeaway_reasons=digest.takeaway_reasons,
        takeaway_rank_mode=digest.takeaway_rank_mode,
        takeaway_refs=digest.takeaway_refs,
        news=[to_news_article_out(article) for article in digest.news],
        github_daily=[to_github_repository_out(repo) for repo in digest.github_daily],
        github_weekly=[to_github_repository_out(repo) for repo in digest.github_weekly],
        stats=digest.stats,
        source_statuses=digest.source_statuses,
        agent_trace=digest.agent_trace,
        llm_model=digest.llm_model,
        summary_mode=digest.summary_mode,
        summary_llm_count=digest.summary_llm_count,
        news_window_hours=digest.news_window_hours,
        interview_window_hours=digest.interview_window_hours,
        official_window_hours=digest.official_window_hours,
        is_fresh=digest.digest_date == today,
    )
