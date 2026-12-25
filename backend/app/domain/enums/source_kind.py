"""内容来源类型枚举：用于区分官方一手信息 / 媒体 / 访谈 / 社区等渠道。"""

from enum import StrEnum


class SourceKind(StrEnum):
    OFFICIAL_BLOG = "official_blog"
    NEWS_MEDIA = "news_media"
    INTERVIEW = "interview"
    RESEARCH = "research"
    COMMUNITY = "community"
    SOCIAL = "social"
    GITHUB = "github"
