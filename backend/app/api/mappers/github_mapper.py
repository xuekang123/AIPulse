"""GitHub 领域模型 → API 模型，并附带语言分布等图表用聚合数据。"""

from collections import Counter

from app.api.schemas.github_schemas import GithubLeaderboardOut, GithubRepositoryOut
from app.domain.enums.trending_period import TrendingPeriod
from app.domain.models.github_repository import GithubRepository
from app.domain.models.news_article import utc_now


def to_github_repository_out(repository: GithubRepository) -> GithubRepositoryOut:
    return GithubRepositoryOut(
        full_name=repository.full_name,
        owner=repository.owner,
        repo_name=repository.repo_name,
        description=repository.description,
        html_url=repository.html_url,
        language=repository.language,
        stars=repository.stars,
        forks=repository.forks,
        stars_gained=repository.stars_gained,
        stars_per_day=repository.stars_per_day,
        growth_source=repository.growth_source,
        topics=repository.topics,
        period=repository.period,
        rank=repository.rank,
    )


def to_leaderboard_out(period: TrendingPeriod, repositories: list[GithubRepository]) -> GithubLeaderboardOut:
    language_counts = Counter(repo.language or "未标注" for repo in repositories)
    # 快照时间取真实抓取时间：优先用榜单里记录的时间，缺失时才退回当前时间
    captured = [repo.captured_at for repo in repositories if repo.captured_at is not None]
    return GithubLeaderboardOut(
        period=period,
        captured_at=max(captured) if captured else utc_now(),
        items=[to_github_repository_out(repo) for repo in repositories],
        language_distribution=dict(language_counts.most_common()),
    )
