"""模型配置接口的出入参。

`api_key` 只出现在入参（LlmSettingsIn / LlmTestIn），出参只有 `api_key_masked`——
这是硬约束，别为了「省事回显」把原文加回响应。
"""

from pydantic import BaseModel, Field


class LlmSettingsIn(BaseModel):
    """保存模型配置：字段都可选，未传表示保持原值。"""

    provider: str | None = Field(default=None, description="auto | openai | ollama | none")
    base_url: str | None = Field(default=None, description="OpenAI 兼容服务的 base url")
    model: str | None = Field(default=None, description="模型名，如 gpt-4o-mini / deepseek-chat")
    api_key: str | None = Field(default=None, description="留空表示不修改已保存的 key")
    clear_api_key: bool = Field(default=False, description="显式清除已保存的 key")


class LlmTestIn(BaseModel):
    """测试连接：可以用表单里尚未保存的值。"""

    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None


class LlmSettingsOut(BaseModel):
    provider: str
    base_url: str
    model: str
    ollama_base_url: str
    has_api_key: bool
    api_key_masked: str
    api_key_source: str = Field(description="env | saved | none")
    key_protection: str
    storage_file: str
    updated_at: str | None = None
    llm_ready: bool
    llm_provider: str
    llm_model: str
    llm_note: str = ""


class LlmTestOut(BaseModel):
    ok: bool
    provider: str
    model: str
    latency_ms: int
    sample: str = ""
    error: str = ""
