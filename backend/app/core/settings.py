"""集中式配置：所有可调参数都从环境变量 / backend/.env 读取。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """AI Pulse Agent 的运行期配置（环境变量前缀 AI_PULSE_）。"""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_prefix="AI_PULSE_",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # -- 基础信息 --
    app_name: str = "AI Pulse Agent"
    app_version: str = "0.11.1"
    api_prefix: str = "/api"
    cors_allow_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # -- 存储 --
    sqlite_path: Path = BACKEND_DIR / "var" / "ai_pulse.sqlite3"

    # -- 抓取 --
    # 20s：OpenAI 的 RSS 单篇体积近 1MB，12s 在并发抓取时会被挤成超时
    http_timeout_seconds: float = 20.0
    http_user_agent: str = "AIPulseAgent/0.2 (+https://github.com/trending)"
    # 出口代理：留空则自动使用 Windows 系统代理（浏览器能上、后端抓不到就是因为这条）
    http_proxy: str = ""
    # 新闻/媒体窗口：决定「今日简报」收录多久以内的稿件
    news_lookback_hours: int = 24
    # 访谈窗口：播客是周更节奏，24 小时窗口会永远为空，因此单独放宽
    interview_lookback_hours: int = 168
    # 官方博客窗口：大厂官方 feed 不是日更（实测 OpenAI 最新一篇已 59 小时前），
    # 48h 会稳定为 0，因此放宽到 72h，并在日报里如实标注「回溯 72 小时」
    official_lookback_hours: int = 72
    news_max_items_per_feed: int = 15
    github_token: str | None = None
    # Hacker News 检索的最低热度，过滤「Fuck XXX」这类只有情绪没有信息量的帖子
    hn_min_points: int = 40
    # Google News 在部分网络不可达：auto 模式下每次启动探测一次，通了才启用
    google_news_mode: str = "auto"  # auto | on | off

    # -- 定时任务 --
    scheduler_enabled: bool = True
    digest_refresh_interval_minutes: int = 180
    github_snapshot_retention_days: int = 45

    # -- LLM（可选：配置后逐条生成中文摘要与日报叙述；未配置则如实标注「规则摘录」） --
    llm_provider: str = "auto"  # auto | openai | ollama | none
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 45.0
    # 本地 Ollama：默认占位地址，auto 模式下探测不到就跳过
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"
    # 单次流水线最多调用多少次模型做逐条摘要（控制成本与耗时）
    llm_summary_max_articles: int = 30
    # 界面上保存的模型配置（key 经 DPAPI 加密）落盘位置；默认与 sqlite 同目录（backend/var/）
    llm_settings_path: Path | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]

    @property
    def llm_ready(self) -> bool:
        """配置层面是否具备模型能力（运行期还会做一次真实探测）。"""
        if self.llm_provider == "none":
            return False
        if self.llm_provider in {"openai"}:
            return bool(self.llm_api_key)
        if self.llm_provider == "ollama":
            return True
        return bool(self.llm_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

