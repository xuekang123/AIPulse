"""GitHub 仓库领域模型：把「今日/本周涨星」与「涨星数据来源」显式建模，避免假数据。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.enums.trending_period import TrendingPeriod

GrowthSource = Literal["snapshot", "estimate", "trending_page"]


class GithubRepository(BaseModel):
    full_name: str
    owner: str
    repo_name: str
    description: str = ""
    html_url: str
    language: str | None = None
    stars: int = 0
    forks: int = 0
    stars_gained: int = 0
    growth_source: GrowthSource = "trending_page"
    topics: list[str] = Field(default_factory=list)
    period: TrendingPeriod = TrendingPeriod.DAILY
    rank: int | None = None
    captured_at: datetime | None = None

    @property
    def stars_per_day(self) -> float:
        days = 1 if self.period == TrendingPeriod.DAILY else 7
        return round(self.stars_gained / days, 1)


class GithubStarSnapshot(BaseModel):
    """某个时间点采集到的 star 数量，是涨星计算的唯一真实依据。"""

    full_name: str
    stars: int
    forks: int
    captured_at: datetime
