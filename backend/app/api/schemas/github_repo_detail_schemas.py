"""GitHub 仓库详情页的阶段响应模型：概览 / README / Issue / 项目解读。

拆分依据是「数据来源与耗时」：概览来自本地日报 + 可选 API 补全，README 走 raw 域名，
Issue 走 API（可能限流），解读要调模型。前端按块加载，所以接口也按块返回。
"""

from pydantic import BaseModel, Field


class RepoRankEntryOut(BaseModel):
    """仓库在某个榜单里的位置（日榜 / 周榜各一份，可能只有其中一个）。"""

    period: str
    rank: int | None = None
    stars_gained: int = 0
    stars_per_day: float = 0
    growth_source: str = "trending_page"
    captured_at: str | None = None


class RepoOverviewOut(BaseModel):
    full_name: str
    owner: str
    repo_name: str
    description: str = ""
    html_url: str
    language: str | None = None
    topics: list[str] = Field(default_factory=list)
    stars: int = 0
    forks: int = 0
    open_issues: int | None = None
    watchers: int | None = None
    license: str = ""
    homepage: str = ""
    created_at: str = ""
    pushed_at: str = ""
    archived: bool = False
    size_kb: int | None = None
    owner_avatar: str = ""
    digest_date: str = ""
    digest_generated_at: str = ""
    daily: RepoRankEntryOut | None = None
    weekly: RepoRankEntryOut | None = None
    # github_api = 元信息来自 GitHub；leaderboard = 只有榜单字段（API 限流或不可达）
    profile_source: str = "leaderboard"
    profile_note: str = ""


class RepoReadmeOutlineItemOut(BaseModel):
    level: int
    title: str


class RepoReadmeOut(BaseModel):
    available: bool = False
    # 空字符串 = 仓库主 README；非空表示 README 里点进来的同仓库文档（如 README.zh-CN.md）
    path: str = ""
    filename: str = ""
    raw_url: str = ""
    text: str = ""
    char_count: int = 0
    truncated: bool = False
    outline: list[RepoReadmeOutlineItemOut] = Field(default_factory=list)
    note: str = ""


class RepoIssueOut(BaseModel):
    number: int
    title: str
    url: str = ""
    comments: int = 0
    reactions: int = 0
    labels: list[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    author: str = ""


class RepoIssuesOut(BaseModel):
    # ok | empty | quota（GitHub 配额用尽）| failed
    state: str = "ok"
    items: list[RepoIssueOut] = Field(default_factory=list)
    note: str = ""
    fetched_at: str | None = None


class RepoTechStackItemOut(BaseModel):
    name: str
    role: str = ""


class RepoIssueFocusOut(BaseModel):
    title: str
    why: str = ""


class RepoInsightOut(BaseModel):
    # llm | rule
    mode: str = "rule"
    model: str = "rule-based"
    one_liner: str = ""
    what_it_does: str = ""
    problem_solved: str = ""
    tech_stack: list[RepoTechStackItemOut] = Field(default_factory=list)
    architecture_zh: str = ""
    impact_zh: str = ""
    who_should_use: list[str] = Field(default_factory=list)
    quick_start: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    issues_focus: list[RepoIssueFocusOut] = Field(default_factory=list)
    maturity_level: str = ""
    maturity_reason: str = ""
    note: str = ""
    generated_at: str = ""
