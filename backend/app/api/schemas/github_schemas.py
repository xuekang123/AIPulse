"""GitHub 榜单接口的响应模型。"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.enums.trending_period import TrendingPeriod


class GithubRepositoryOut(BaseModel):
    full_name: str
    owner: str
    repo_name: str
    description: str = ""
    html_url: str
    language: str | None = None
    stars: int = 0
    forks: int = 0
    stars_gained: int = 0
    stars_per_day: float = 0
    growth_source: str = "trending_page"
    topics: list[str] = Field(default_factory=list)
    period: TrendingPeriod
    rank: int | None = None


class GithubLeaderboardOut(BaseModel):
    period: TrendingPeriod
    captured_at: datetime
    items: list[GithubRepositoryOut] = Field(default_factory=list)
    language_distribution: dict[str, int] = Field(default_factory=dict)
