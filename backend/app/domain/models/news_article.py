"""新闻领域模型：一条资讯的最小完整表示（含分类、重要度、渠道与来源标记）。"""

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.registry.ai_company_catalog import get_company_profile


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NewsArticle(BaseModel):
    id: str
    title: str
    url: str
    source_name: str
    source_kind: SourceKind
    company_key: str
    category: NewsCategory = NewsCategory.INDUSTRY_VIEW
    published_at: datetime
    raw_snippet: str = ""
    # ai_summary 只存模型生成的中文摘要；summary_mode 说明它到底是模型写的还是原文摘录
    ai_summary: str = ""
    summary_mode: str = "excerpt"  # llm | excerpt
    importance_score: int = Field(default=50, ge=0, le=100)
    tags: list[str] = Field(default_factory=list)
    language: str = "en"
    is_stale_snapshot: bool = False
    fetched_at: datetime = Field(default_factory=utc_now)

    @property
    def company_label(self) -> str:
        return get_company_profile(self.company_key).display_name

    def to_api_dict(self) -> dict[str, Any]:
        """给 API 层的扁平结构：前端拿到即可渲染，无需再查目录。"""
        profile = get_company_profile(self.company_key)
        return {
            **self.model_dump(mode="json"),
            "company_label": profile.display_name,
            "company_color": profile.brand_color,
            "company_region": profile.region,
        }
