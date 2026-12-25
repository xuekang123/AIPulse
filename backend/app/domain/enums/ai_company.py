"""公司枚举：覆盖海外一线实验室、国内大厂与新兴机构，便于分类筛选。"""

from enum import StrEnum


class AiCompany(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE_DEEPMIND = "google_deepmind"
    META_AI = "meta_ai"
    MICROSOFT = "microsoft"
    NVIDIA = "nvidia"
    XAI = "xai"
    MISTRAL = "mistral"
    PERPLEXITY = "perplexity"
    HUGGING_FACE = "hugging_face"
    DEEPSEEK = "deepseek"
    ALIBABA_QWEN = "alibaba_qwen"
    BYTEDANCE_DOUBAO = "bytedance_doubao"
    BAIDU = "baidu"
    ZHIPU = "zhipu"
    MOONSHOT = "moonshot"
    MINIMAX = "minimax"
    OTHER = "other"
