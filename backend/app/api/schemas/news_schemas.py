"""新闻接口的请求 / 响应模型。"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind


class NewsArticleOut(BaseModel):
    id: str
    title: str
    url: str
    source_name: str
    source_kind: SourceKind
    company_key: str
    company_label: str
    company_color: str
    company_region: str
    category: NewsCategory
    published_at: datetime
    # 原文摘录：始终是「原文引用」，不冒充 AI 摘要
    raw_snippet: str = ""
    # AI 摘要：仅当 summary_mode == "llm" 时才有内容
    ai_summary: str = ""
    summary_mode: str = "excerpt"  # llm | excerpt
    importance_score: int = 0
    tags: list[str] = Field(default_factory=list)
    language: str = "en"
    is_stale_snapshot: bool = False


class NewsListOut(BaseModel):
    # total 是满足条件的**总数**，items 只是当前页
    total: int
    limit: int = 0
    offset: int = 0
    has_more: bool = False
    items: list[NewsArticleOut] = Field(default_factory=list)


class NewsFilterOptionsOut(BaseModel):
    companies: list[dict] = Field(default_factory=list)
    categories: list[dict] = Field(default_factory=list)
    source_kinds: list[dict] = Field(default_factory=list)


class TranslationOut(BaseModel):
    """译文与它的真实来源：llm = 模型翻译，machine = 公开机器翻译，none = 未翻译。"""

    title_zh: str = ""
    summary_zh: str = ""
    source: str = "none"  # llm | machine | none
    model: str = ""
    note: str = ""


class ContentOut(BaseModel):
    """原文正文抽取结果：ok=false 时 text 为空，fallback_text 是 RSS 摘要（明确不是全文）。"""

    ok: bool = False
    text: str = ""
    chars: int = 0
    note: str = ""
    source: str = "rss"  # page=抓原页面 | feed=该站 RSS 全文 | rss=只有摘要
    fallback_text: str = ""
    # 正文按段翻译的块大小与总块数，前端据此做滚动加载
    chunk_size: int = 0
    chunk_count: int = 0
    # 原文分块：前端做「译文 / 原文对照」用，与 chunk_size 切法一致
    chunks: list[str] = Field(default_factory=list)
    # Google News 之类聚合器的中转链接会解析成发布方真实地址，前端「打开原文」与内嵌窗口都用它
    original_url: str = ""
    is_aggregator_link: bool = False


class ContentChunkOut(BaseModel):
    index: int
    text_zh: str = ""
    source: str = "none"
    model: str = ""


class ContentTranslationOut(BaseModel):
    text_zh: str = ""
    chars: int = 0
    # llm = 模型翻译，machine = 公开机器翻译，none = 没翻（正文是中文或没有可用通道）
    source: str = "none"
    note: str = ""
    # 已缓存的分块译文：前端先渲染这些，滚动到未译区再按需补
    chunks: list[ContentChunkOut] = Field(default_factory=list)


class ContentChunkRequestIn(BaseModel):
    """正文分块翻译请求：一次最多 4 块，避免单次请求等太久。"""

    indices: list[int] = Field(default_factory=list, max_length=4)


class ContentChunkBatchOut(BaseModel):
    chunk_size: int = 0
    chunk_count: int = 0
    items: list[ContentChunkOut] = Field(default_factory=list)


class InsightEntitiesOut(BaseModel):
    companies: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    numbers: list[str] = Field(default_factory=list)


class InsightOut(BaseModel):
    """站内解读：mode=llm 才是模型解读，mode=rule 只是结构化速读。"""

    mode: str = "rule"
    model: str = "rule-based"
    summary_zh: str = ""
    background_zh: str = ""
    key_points: list[str] = Field(default_factory=list)
    why_it_matters: str = ""
    impact_zh: str = ""
    watch_items: list[str] = Field(default_factory=list)
    entities: InsightEntitiesOut = Field(default_factory=InsightEntitiesOut)
    note: str = ""


class MediaOut(BaseModel):
    """音视频识别结果：can_embed=null 表示未知，由前端试内嵌后降级。"""

    kind: str = "web"  # web | video | podcast | github
    provider: str = ""
    embed_url: str = ""
    can_embed: bool | None = None
    note: str = ""
    transcript_supported: bool = False
    transcript_note: str = ""


class NewsDetailOut(BaseModel):
    article: NewsArticleOut
    translation: TranslationOut = Field(default_factory=TranslationOut)
    content: ContentOut = Field(default_factory=ContentOut)
    content_translation: ContentTranslationOut = Field(default_factory=ContentTranslationOut)
    insight: InsightOut = Field(default_factory=InsightOut)
    media: MediaOut = Field(default_factory=MediaOut)
    generated_at: datetime


# ---- 分阶段加载（v0.9）：前端按模块并发取，谁先好谁先上屏 ----


class NewsOverviewOut(BaseModel):
    """阶段一：身份信息 + 内嵌能力，只读本地数据，通常几十毫秒返回。"""

    article: NewsArticleOut
    media: MediaOut = Field(default_factory=MediaOut)


class ArticleSourceOut(BaseModel):
    """阶段二：原文真实地址（聚合器中转链接会被解析成发布方页面）。"""

    url: str = ""
    is_aggregator_link: bool = False
    # true = 认得出是聚合器中转链接，但这次没解析成功，前端需说明「只能去外站看」
    resolve_failed: bool = False
    media: MediaOut = Field(default_factory=MediaOut)


class ArticleContentStageOut(BaseModel):
    """阶段四：正文抽取 + 分块 + 首屏两块译文。"""

    content: ContentOut = Field(default_factory=ContentOut)
    content_translation: ContentTranslationOut = Field(default_factory=ContentTranslationOut)


class NewsTranslationBatchIn(BaseModel):
    """列表页批量补译请求：一次最多 40 条 id（后端每轮只新翻 6 条，避免拖慢首屏）。"""

    ids: list[str] = Field(default_factory=list, max_length=40)


class NewsTranslationItemOut(BaseModel):
    article_id: str
    title_zh: str = ""
    summary_zh: str = ""
    source: str = "none"
    model: str = ""
    note: str = ""


class NewsTranslationBatchOut(BaseModel):
    items: list[NewsTranslationItemOut] = Field(default_factory=list)
    # 本轮之后还有多少条没翻（前端据此决定要不要再请求一轮）
    pending: int = 0
