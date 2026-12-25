"""详情页阶段三：标题与摘要的中文翻译（模型优先，回退公开机器翻译）。

这一阶段要调模型（2~8 秒），是「标题为什么先显示英文」的唯一原因，
所以单独成阶段：前端先渲染原文标题，中文到了原地替换，不阻塞正文与解读。
"""

from app.domain.models.news_article import NewsArticle
from app.services.translation.translation_service import translate_article


def build_translation(article: NewsArticle, *, refresh: bool = False) -> dict:
    translation = translate_article(
        article.id,
        article.title,
        article.raw_snippet or article.ai_summary,
        force=refresh,
    )
    return {
        "title_zh": translation.title_zh,
        "summary_zh": translation.summary_zh,
        "source": translation.source,
        "model": translation.model,
        "note": translation.note,
    }
