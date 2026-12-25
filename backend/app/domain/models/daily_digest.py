"""日报领域模型：一天的全部产出（AI 动态 + GitHub 双榜 + 统计 + 采集状态 + Agent 轨迹）。"""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.domain.models.github_repository import GithubRepository
from app.domain.models.news_article import NewsArticle


class SourceStatus(BaseModel):
    source_name: str
    source_kind: str
    status: str  # ok | empty | failed | fallback
    item_count: int = 0
    latency_ms: int = 0
    message: str = ""


class DigestStats(BaseModel):
    total_news: int = 0
    total_repositories: int = 0
    company_counts: dict[str, int] = Field(default_factory=dict)
    category_counts: dict[str, int] = Field(default_factory=dict)
    source_kinds: dict[str, int] = Field(default_factory=dict)
    interview_count: int = 0
    fallback_item_count: int = 0


class TakeawayRef(BaseModel):
    """日报要点的溯源信息：index 对应 key_takeaways 的下标，用于站内跳转。

    要点本身是「日报层的一句话结论」，不是新闻标题，所以原来没有可点的外链；
    这里补上它出自哪条新闻 / 哪个仓库，前端据此渲染成站内详情页链接。
    """

    index: int
    kind: str = "news"  # news | github
    news_id: str = ""
    # kind=github 时给 owner/repo，前端可直接进站内仓库详情页
    repo_full_name: str = ""
    label: str = ""


class DailyDigest(BaseModel):
    digest_date: date
    generated_at: datetime
    headline: str = ""
    overview: str = ""
    key_takeaways: list[str] = Field(default_factory=list)
    # 与 key_takeaways 一一对应：这条为什么值得关注
    # （模型模式由模型写；规则模式只给分数/来源/时间等可核对事实，界面会标明）
    takeaway_reasons: list[str] = Field(default_factory=list)
    # llm = 模型按重要性排过序；rule = 按重要度规则排序
    takeaway_rank_mode: str = "rule"
    takeaway_refs: list[TakeawayRef] = Field(default_factory=list)
    news: list[NewsArticle] = Field(default_factory=list)
    github_daily: list[GithubRepository] = Field(default_factory=list)
    github_weekly: list[GithubRepository] = Field(default_factory=list)
    stats: DigestStats = Field(default_factory=DigestStats)
    source_statuses: list[SourceStatus] = Field(default_factory=list)
    agent_trace: list[str] = Field(default_factory=list)
    llm_model: str = "rule-based"
    # 条目摘要的真实来源：llm（模型生成）| excerpt（原文摘录）
    summary_mode: str = "excerpt"
    summary_llm_count: int = 0
    # 日报实际使用的收录窗口，前端据此如实说明「近 24 小时新闻 + 近 7 天访谈」
    news_window_hours: int = 24
    interview_window_hours: int = 168
    # 官方博客单独放宽（大厂官方 feed 不是日更），单独暴露以便前端标注
    official_window_hours: int = 72
