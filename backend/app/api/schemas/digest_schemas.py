"""日报接口的响应模型（与 DailyDigest 领域模型一一对应，便于前端类型生成）。"""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.api.schemas.github_schemas import GithubRepositoryOut
from app.api.schemas.news_schemas import NewsArticleOut
from app.domain.models.daily_digest import DigestStats, SourceStatus, TakeawayRef


class DailyDigestOut(BaseModel):
    digest_date: date
    generated_at: datetime
    headline: str = ""
    overview: str = ""
    key_takeaways: list[str] = Field(default_factory=list)
    # 与 key_takeaways 一一对应：这条为什么值得关注（模型写，或无模型时的事实理由）
    takeaway_reasons: list[str] = Field(default_factory=list)
    # llm = 模型比较后排序；rule = 按重要度规则排序
    takeaway_rank_mode: str = "rule"
    # 要点溯源：index 指向 key_takeaways 的下标；模型归纳的要点可能没有对应单条来源
    takeaway_refs: list[TakeawayRef] = Field(default_factory=list)
    news: list[NewsArticleOut] = Field(default_factory=list)
    github_daily: list[GithubRepositoryOut] = Field(default_factory=list)
    github_weekly: list[GithubRepositoryOut] = Field(default_factory=list)
    stats: DigestStats
    source_statuses: list[SourceStatus] = Field(default_factory=list)
    agent_trace: list[str] = Field(default_factory=list)
    llm_model: str = "rule-based"
    # 摘要真实来源与收录窗口：前端据此如实标注，而不是笼统写「AI 摘要」
    summary_mode: str = "excerpt"
    summary_llm_count: int = 0
    news_window_hours: int = 24
    interview_window_hours: int = 168
    official_window_hours: int = 72
    is_fresh: bool = True


class DigestDateListOut(BaseModel):
    dates: list[str] = Field(default_factory=list)


class RefreshStatusOut(BaseModel):
    running: bool = False
    run_id: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    last_error: str | None = None
    last_digest_date: str | None = None
