"""抓取层的通用数据结构：任何渠道抓到的原始条目先统一成 RawNewsItem，再进入分类流水线。"""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.domain.enums.source_kind import SourceKind


@dataclass
class RawNewsItem:
    title: str
    url: str
    summary: str
    published_at: datetime
    source_name: str
    source_kind: SourceKind
    company_hint: str | None = None
    language: str = "en"
    priority: int = 60
    tags: list[str] = field(default_factory=list)

    @staticmethod
    def now() -> datetime:
        return datetime.now(timezone.utc)
