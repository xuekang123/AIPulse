"""详情页聚合：把五个阶段拼成一次完整响应，供「重新解析」与兼容接口使用。

阶段拆分见 `services/news/stages/`：
1. article_overview_stage —— 身份信息 + 内嵌能力（只读本地）
2. article_source_stage   —— 解析发布方真实地址（出网）
3. article_translation_stage —— 标题/摘要中译（调模型）
4. article_content_stage  —— 正文抽取 + 首屏分块翻译（出网 + 调模型，最慢）
5. article_insight_stage  —— 站内解读（依赖上面两步的结果）

前端默认不再等这个聚合接口：它分别请求五个阶段，谁先好谁先上屏（v0.9）。
这里的顺序仍然是「翻译 → 正文 → 解读」，因为解读要用中文摘要与正文做依据；
每一步失败都只降级不抛错——详情页宁可少一块内容，也不能整页 500。
"""

from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.models.news_article import NewsArticle
from app.services.news.stages.article_content_stage import build_content
from app.services.news.stages.article_insight_stage import build_insight
from app.services.news.stages.article_overview_stage import build_overview
from app.services.news.stages.article_source_stage import build_source
from app.services.news.stages.article_translation_stage import build_translation

logger = get_logger(__name__)


def build_article_detail(article: NewsArticle, *, refresh: bool = False) -> dict:
    overview = build_overview(article)
    source = build_source(article)
    translation = build_translation(article, refresh=refresh)
    body = build_content(article, source["url"], refresh=refresh)
    insight = build_insight(article, source["url"], refresh=refresh)

    return {
        "article": overview["article"],
        # 地址解析后媒体类型可能变，以解析结果为准
        "media": source["media"],
        "translation": translation,
        "content": body["content"],
        "content_translation": body["content_translation"],
        "insight": insight,
        "original_url": source["url"],
        "is_aggregator_link": source["is_aggregator_link"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
