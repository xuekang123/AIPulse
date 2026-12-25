"""渠道目录：RSS 清单、定向检索词、外部服务地址。

清单是「按实测可达性筛过的」：每条都跑过真实请求，只保留能拿到当期内容的源。
换网络环境（例如系统级代理生效）后，可以重新用 backend/probe_candidate_feeds.py 复测。
"""

from dataclasses import dataclass

from app.domain.enums.ai_company import AiCompany
from app.domain.enums.source_kind import SourceKind

# ---- 外部服务入口 ----
GOOGLE_NEWS_RSS_SEARCH_URL = "https://news.google.com/rss/search"
HACKER_NEWS_ALGOLIA_SEARCH_URL = "https://hn.algolia.com/api/v1/search"
GITHUB_TRENDING_BASE_URL = "https://github.com/trending"
GITHUB_SEARCH_API_URL = "https://api.github.com/search/repositories"
ANTHROPIC_NEWS_PAGE_URL = "https://www.anthropic.com/news"


@dataclass(frozen=True)
class NewsFeedSource:
    """一条可抓取的 RSS / Atom 源。priority 越高，新闻重要度基线越高。"""

    source_name: str
    feed_url: str
    source_kind: SourceKind
    language: str = "en"
    default_company: str = AiCompany.OTHER
    priority: int = 60
    lookback_hours: int | None = None


# ---- 官方一手：大厂自己发的口径 ----
OFFICIAL_FEED_SOURCES: tuple[NewsFeedSource, ...] = (
    NewsFeedSource(
        source_name="OpenAI 官方",
        feed_url="https://openai.com/news/rss.xml",
        source_kind=SourceKind.OFFICIAL_BLOG,
        default_company=AiCompany.OPENAI,
        priority=94,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Google DeepMind 官方",
        feed_url="https://deepmind.google/blog/rss.xml",
        source_kind=SourceKind.OFFICIAL_BLOG,
        default_company=AiCompany.GOOGLE_DEEPMIND,
        priority=92,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Microsoft Research 官方",
        feed_url="https://www.microsoft.com/en-us/research/feed/",
        source_kind=SourceKind.RESEARCH,
        default_company=AiCompany.MICROSOFT,
        priority=86,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Meta Engineering 官方",
        feed_url="https://engineering.fb.com/feed/",
        source_kind=SourceKind.OFFICIAL_BLOG,
        default_company=AiCompany.META_AI,
        priority=84,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Hugging Face 官方",
        feed_url="https://huggingface.co/blog/feed.xml",
        source_kind=SourceKind.OFFICIAL_BLOG,
        default_company=AiCompany.HUGGING_FACE,
        priority=84,
        lookback_hours=168,
    ),
    # 下面两个是「官方博客可达性」的补位：大厂主站 feed 在本地网络多不可达，
    # 但 AWS / Google Research 的子站 feed 实测可拉，且有 24~48h 内的新内容
    NewsFeedSource(
        source_name="AWS 机器学习博客",
        feed_url="https://aws.amazon.com/blogs/machine-learning/feed/",
        source_kind=SourceKind.OFFICIAL_BLOG,
        priority=82,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="Google Research 官方",
        feed_url="https://research.google/blog/rss/",
        source_kind=SourceKind.RESEARCH,
        default_company=AiCompany.GOOGLE_DEEPMIND,
        priority=84,
        lookback_hours=72,
    ),
)


# ---- 科技媒体：海外 + 国内，泛科技源靠 AI 相关性闸门过滤 ----
MEDIA_FEED_SOURCES: tuple[NewsFeedSource, ...] = (
    NewsFeedSource(
        source_name="TechCrunch AI",
        feed_url="https://techcrunch.com/category/artificial-intelligence/feed/",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=82,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="The Decoder",
        feed_url="https://the-decoder.com/feed/",
        source_kind=SourceKind.NEWS_MEDIA,
        language="en",
        priority=80,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="The Verge AI",
        feed_url="https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=80,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="Ars Technica AI",
        feed_url="https://arstechnica.com/ai/feed/",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=78,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="MIT Technology Review",
        feed_url="https://www.technologyreview.com/topic/artificial-intelligence/feed",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=78,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="WIRED AI",
        feed_url="https://www.wired.com/feed/tag/ai/latest/rss",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=76,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="MarkTechPost",
        feed_url="https://www.marktechpost.com/feed/",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=72,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="TechCrunch 主站（AI 过滤）",
        feed_url="https://techcrunch.com/feed/",
        source_kind=SourceKind.NEWS_MEDIA,
        priority=70,
        lookback_hours=48,
    ),
    NewsFeedSource(
        source_name="爱范儿",
        feed_url="https://www.ifanr.com/feed",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=76,
        lookback_hours=48,
    ),
    NewsFeedSource(
        source_name="少数派",
        feed_url="https://sspai.com/feed",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=68,
        lookback_hours=48,
    ),
    NewsFeedSource(
        source_name="量子位",
        feed_url="https://www.qbitai.com/feed",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=80,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="InfoQ 中文 AI",
        feed_url="https://www.infoq.cn/feed/ai",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=74,
        lookback_hours=72,
    ),
    NewsFeedSource(
        source_name="IT之家（AI 过滤）",
        feed_url="https://www.ithome.com/rss/",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=68,
        lookback_hours=48,
    ),
    NewsFeedSource(
        source_name="虎嗅（AI 过滤）",
        feed_url="https://www.huxiu.com/rss/0.xml",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=66,
        lookback_hours=48,
    ),
    NewsFeedSource(
        source_name="Solidot",
        feed_url="https://www.solidot.org/index.rss",
        source_kind=SourceKind.NEWS_MEDIA,
        language="zh",
        priority=66,
        lookback_hours=72,
    ),
)


# ---- 访谈 / 一手人物声音：播客与独立作者，覆盖「员工、前员工、投资人」视角 ----
INTERVIEW_FEED_SOURCES: tuple[NewsFeedSource, ...] = (
    NewsFeedSource(
        source_name="Latent Space（工程师访谈）",
        feed_url="https://www.latent.space/feed",
        source_kind=SourceKind.INTERVIEW,
        priority=90,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Lex Fridman Podcast",
        feed_url="https://lexfridman.com/feed/podcast/",
        source_kind=SourceKind.INTERVIEW,
        priority=88,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="No Priors（投资人与创始人访谈）",
        feed_url="https://feeds.megaphone.fm/nopriors",
        source_kind=SourceKind.INTERVIEW,
        priority=86,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Interconnects（前 OpenAI 研究员）",
        feed_url="https://www.interconnects.ai/feed",
        source_kind=SourceKind.INTERVIEW,
        priority=82,
        lookback_hours=168,
    ),
    NewsFeedSource(
        source_name="Simon Willison 观察（独立开发者）",
        feed_url="https://simonwillison.net/atom/everything/",
        source_kind=SourceKind.COMMUNITY,
        priority=76,
        lookback_hours=168,
    ),
)


# ---- Hacker News 访谈检索：人名 / 访谈词，补「内部人怎么讲」的一手现场 ----
INTERVIEW_HN_QUERIES: tuple[tuple[str, str], ...] = (
    ("Dario Amodei interview", AiCompany.ANTHROPIC),
    ("Sam Altman interview", AiCompany.OPENAI),
    ("Demis Hassabis interview", AiCompany.GOOGLE_DEEPMIND),
    ("AI researcher interview", AiCompany.OTHER),
    ("Anthropic engineer", AiCompany.ANTHROPIC),
    ("OpenAI researcher", AiCompany.OPENAI),
)

# ---- Hacker News 公司动态检索：补齐官方 RSS 不可达的大厂（Google / NVIDIA / xAI / Microsoft） ----
COMPANY_HN_QUERIES: tuple[tuple[str, str], ...] = (
    ("Google Gemini", AiCompany.GOOGLE_DEEPMIND),
    ("NVIDIA AI", AiCompany.NVIDIA),
    ("Microsoft Copilot", AiCompany.MICROSOFT),
    ("Grok xAI", AiCompany.XAI),
    ("Mistral", AiCompany.MISTRAL),
    ("Meta Llama", AiCompany.META_AI),
    ("Hugging Face", AiCompany.HUGGING_FACE),
    ("DeepSeek", AiCompany.DEEPSEEK),
    ("Alibaba Qwen", AiCompany.ALIBABA_QWEN),
    ("Moonshot Kimi", AiCompany.MOONSHOT),
    ("Zhipu GLM", AiCompany.ZHIPU),
    ("MiniMax", AiCompany.MINIMAX),
)

# ---- Hacker News 主题检索：公司名之外再按议题补位，让「资本 / 算力 / 开源 / 监管」分类也有真实条目 ----
TOPIC_HN_QUERIES: tuple[str, ...] = (
    "AI startup funding round",
    "AI chip GPU data center",
    "open-source LLM release",
    "AI regulation lawsuit",
)

# ---- Google News 检索词：仅在探测到可达时启用（见 google_news_probe_tool） ----
GOOGLE_NEWS_INTERVIEW_QUERIES: tuple[tuple[str, str], ...] = (
    ('Anthropic interview "Dario Amodei"', AiCompany.ANTHROPIC),
    ('OpenAI interview researcher', AiCompany.OPENAI),
    ('"Google DeepMind" interview researcher', AiCompany.GOOGLE_DEEPMIND),
)

GOOGLE_NEWS_COMPANY_QUERIES: tuple[tuple[str, str], ...] = (
    ('"OpenAI" when:1d', AiCompany.OPENAI),
    ('"Anthropic" OR "Claude" when:1d', AiCompany.ANTHROPIC),
    ('"Google Gemini" OR "DeepMind" when:1d', AiCompany.GOOGLE_DEEPMIND),
    ('"NVIDIA" AI when:1d', AiCompany.NVIDIA),
    ('"Microsoft" AI when:1d', AiCompany.MICROSOFT),
    ('"xAI" OR "Grok" when:1d', AiCompany.XAI),
)

# ---- GitHub 涨星榜设置 ----
GITHUB_HOT_SEARCH_WINDOW_DAYS: dict[str, int] = {"daily": 7, "weekly": 30}
GITHUB_HOT_SEARCH_TOPICS: tuple[str, ...] = ("llm", "ai-agents", "ai", "machine-learning")
