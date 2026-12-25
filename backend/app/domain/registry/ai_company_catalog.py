"""公司档案目录：品牌名、地区分组、配色、官方一手订阅源与检索关键词。

新增一家公司只需在这里追加一条 CompanyProfile，抓取、分类、前端筛选项会自动生效。
"""

from dataclasses import dataclass, field

from app.domain.enums.ai_company import AiCompany

REGION_OVERSEAS = "overseas"
REGION_CHINA = "china"
REGION_OTHER = "other"

REGION_LABELS = {
    REGION_OVERSEAS: "海外一线",
    REGION_CHINA: "国内大厂",
    REGION_OTHER: "其他机构",
}


@dataclass(frozen=True)
class CompanyProfile:
    key: AiCompany
    display_name: str
    english_name: str
    region: str
    brand_color: str
    official_feeds: tuple[str, ...] = field(default_factory=tuple)
    news_query: str = ""
    aliases: tuple[str, ...] = field(default_factory=tuple)


COMPANY_PROFILES: tuple[CompanyProfile, ...] = (
    CompanyProfile(
        key=AiCompany.OPENAI,
        display_name="OpenAI",
        english_name="OpenAI",
        region=REGION_OVERSEAS,
        brand_color="#10a37f",
        official_feeds=("https://openai.com/news/rss.xml",),
        news_query='"OpenAI" AI',
        aliases=("openai", "chatgpt", "sam altman", "sora", "gpt-5"),
    ),
    CompanyProfile(
        key=AiCompany.ANTHROPIC,
        display_name="Anthropic",
        english_name="Anthropic",
        region=REGION_OVERSEAS,
        brand_color="#d97757",
        official_feeds=("https://www.anthropic.com/rss.xml",),
        news_query='"Anthropic" OR "Claude"',
        aliases=("anthropic", "claude", "dario amodei", "constitutional ai"),
    ),
    CompanyProfile(
        key=AiCompany.GOOGLE_DEEPMIND,
        display_name="Google / DeepMind",
        english_name="Google DeepMind",
        region=REGION_OVERSEAS,
        brand_color="#4285f4",
        official_feeds=(
            "https://deepmind.google/blog/rss.xml",
            "https://blog.google/technology/ai/rss/",
        ),
        news_query='"Google DeepMind" OR "Gemini"',
        aliases=("google", "deepmind", "gemini", "demis hassabis", "sundar pichai"),
    ),
    CompanyProfile(
        key=AiCompany.META_AI,
        display_name="Meta AI",
        english_name="Meta AI",
        region=REGION_OVERSEAS,
        brand_color="#0866ff",
        official_feeds=("https://ai.meta.com/blog/rss/",),
        news_query='"Meta AI" OR "Llama"',
        aliases=("meta", "llama", "yann lecun", "facebook ai"),
    ),
    CompanyProfile(
        key=AiCompany.MICROSOFT,
        display_name="Microsoft AI",
        english_name="Microsoft AI",
        region=REGION_OVERSEAS,
        brand_color="#7fba00",
        official_feeds=("https://blogs.microsoft.com/ai/feed/",),
        news_query='"Microsoft AI" OR "Copilot"',
        aliases=("microsoft", "copilot", "azure ai", "mustafa suleyman"),
    ),
    CompanyProfile(
        key=AiCompany.NVIDIA,
        display_name="NVIDIA",
        english_name="NVIDIA",
        region=REGION_OVERSEAS,
        brand_color="#76b900",
        official_feeds=("https://blogs.nvidia.com/feed/",),
        news_query='"NVIDIA" AI chip',
        aliases=("nvidia", "cuda", "jensen huang", "blackwell"),
    ),
    CompanyProfile(
        key=AiCompany.XAI,
        display_name="xAI",
        english_name="xAI",
        region=REGION_OVERSEAS,
        brand_color="#1d1d1f",
        news_query='"xAI" OR "Grok"',
        aliases=("xai", "grok", "elon musk"),
    ),
    CompanyProfile(
        key=AiCompany.MISTRAL,
        display_name="Mistral AI",
        english_name="Mistral AI",
        region=REGION_OVERSEAS,
        brand_color="#ff7000",
        news_query='"Mistral AI"',
        aliases=("mistral", "mixtral"),
    ),
    CompanyProfile(
        key=AiCompany.PERPLEXITY,
        display_name="Perplexity",
        english_name="Perplexity AI",
        region=REGION_OVERSEAS,
        brand_color="#20808d",
        news_query='"Perplexity AI"',
        aliases=("perplexity", "aravind srinivas"),
    ),
    CompanyProfile(
        key=AiCompany.HUGGING_FACE,
        display_name="Hugging Face",
        english_name="Hugging Face",
        region=REGION_OVERSEAS,
        brand_color="#ffd21e",
        official_feeds=("https://huggingface.co/blog/feed.xml",),
        news_query='"Hugging Face" open model',
        aliases=("hugging face", "huggingface", "transformers"),
    ),
    CompanyProfile(
        key=AiCompany.DEEPSEEK,
        display_name="DeepSeek 深度求索",
        english_name="DeepSeek",
        region=REGION_CHINA,
        brand_color="#4d6bfe",
        news_query='"DeepSeek" 模型',
        aliases=("deepseek", "深度求索"),
    ),
    CompanyProfile(
        key=AiCompany.ALIBABA_QWEN,
        display_name="阿里通义千问",
        english_name="Alibaba Qwen",
        region=REGION_CHINA,
        brand_color="#ff6a00",
        news_query='"通义千问" OR "Qwen"',
        aliases=("qwen", "通义", "阿里云", "alibaba"),
    ),
    CompanyProfile(
        key=AiCompany.BYTEDANCE_DOUBAO,
        display_name="字节豆包",
        english_name="ByteDance Doubao",
        region=REGION_CHINA,
        brand_color="#325ab4",
        news_query='"豆包" OR "字节跳动" AI',
        aliases=("豆包", "doubao", "字节跳动", "bytedance", "seed"),
    ),
    CompanyProfile(
        key=AiCompany.BAIDU,
        display_name="百度文心",
        english_name="Baidu ERNIE",
        region=REGION_CHINA,
        brand_color="#2932e1",
        news_query='"文心一言" OR "百度" 大模型',
        aliases=("百度", "文心", "ernie", "baidu"),
    ),
    CompanyProfile(
        key=AiCompany.ZHIPU,
        display_name="智谱 AI",
        english_name="Zhipu AI",
        region=REGION_CHINA,
        brand_color="#3f5efb",
        news_query='"智谱" OR "GLM" 大模型',
        aliases=("智谱", "zhipu", "glm", "chatglm"),
    ),
    CompanyProfile(
        key=AiCompany.MOONSHOT,
        display_name="月之暗面 Kimi",
        english_name="Moonshot AI",
        region=REGION_CHINA,
        brand_color="#6b4fbb",
        news_query='"月之暗面" OR "Kimi" 大模型',
        aliases=("月之暗面", "moonshot", "kimi"),
    ),
    CompanyProfile(
        key=AiCompany.MINIMAX,
        display_name="MiniMax",
        english_name="MiniMax",
        region=REGION_CHINA,
        brand_color="#00b3a6",
        news_query='"MiniMax" 大模型',
        aliases=("minimax", "海螺"),
    ),
    CompanyProfile(
        key=AiCompany.OTHER,
        display_name="其他机构",
        english_name="Other players",
        region=REGION_OTHER,
        brand_color="#8b8b8b",
        aliases=(),
    ),
)

COMPANY_BY_KEY: dict[str, CompanyProfile] = {profile.key: profile for profile in COMPANY_PROFILES}


def get_company_profile(company_key: str) -> CompanyProfile:
    """未知公司统一回落到 OTHER，避免抓取到新玩家时整条流水线失败。"""
    return COMPANY_BY_KEY.get(company_key, COMPANY_BY_KEY[AiCompany.OTHER])


def list_company_profiles() -> list[CompanyProfile]:
    return [profile for profile in COMPANY_PROFILES if profile.key != AiCompany.OTHER]
