"""首页「近一个月最热」板块的响应契约：资讯热度 Top、开源 Star 增量 Top 与口径统计。"""

from datetime import datetime

from pydantic import BaseModel, Field


class MonthlyHighlightArticle(BaseModel):
    """一条月度热点资讯：news_id 用于站内跳转，title_zh 只在已有缓存时才有值。"""

    rank: int
    news_id: str
    title: str
    title_zh: str = ""
    company_label: str
    company_key: str
    category_label: str
    source_name: str
    source_kind_label: str
    importance_score: int
    published_at: datetime
    #: 上榜理由：只写可核对事实（名次、分数、机构、时长）
    reason: str


class MonthlyHighlightRepo(BaseModel):
    """一个月度热门仓库。

    ``basis`` 说明这份排名用的是哪种口径：
    - ``star_gain``：窗口内最早与最新 Star 快照的差值（数据攒够后优先用这个）；
    - ``board_appearance``：窗口内出现在日榜快照里的次数（快照不足两天时的兜底）。
    """

    rank: int
    full_name: str
    stars: int
    gained: int
    appearances: int = 0
    basis: str = "star_gain"
    language: str = ""
    description: str = ""
    html_url: str = ""


class MonthlyHighlightCount(BaseModel):
    """按公司 / 分类的条目数，用于「本月谁最刷屏」。"""

    key: str
    label: str
    count: int


class MonthlyHighlightOut(BaseModel):
    window_days: int
    generated_at: datetime
    total_articles: int
    articles: list[MonthlyHighlightArticle] = Field(default_factory=list)
    repositories: list[MonthlyHighlightRepo] = Field(default_factory=list)
    top_companies: list[MonthlyHighlightCount] = Field(default_factory=list)
    top_categories: list[MonthlyHighlightCount] = Field(default_factory=list)
    #: 一段由统计数字拼出的事实口径说明（非模型推断）
    summary: str
    #: 开源侧没有足够快照时的说明，前端据此如实提示
    repo_note: str = ""
