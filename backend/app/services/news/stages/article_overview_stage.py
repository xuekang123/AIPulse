"""详情页阶段一：文章身份信息 + 内嵌能力（只用本地数据，**绝不出网**、不调模型）。

为什么单独抽一层：详情页原来是「一个接口等全部算完」，用户要盯着空白等十几秒。
拆开之后这一阶段只读库 + 按 URL 判断媒体类型，通常几十毫秒返回，
标题、机构、分类、来源、摘要、右侧原站入口都能立刻上屏。

注意用 `detect_media_offline`：`detect_media` 对未知站点会探响应头（1~5 秒），
放在首屏就等于没拆——「能否内嵌」的结论交给 source 阶段补。
"""

from app.api.mappers.media_mapper import to_media_payload
from app.api.mappers.news_mapper import to_news_article_out
from app.domain.models.news_article import NewsArticle
from app.services.media.media_embed_service import detect_media_offline


def build_overview(article: NewsArticle) -> dict:
    media = detect_media_offline(article.url)
    return {
        "article": to_news_article_out(article).model_dump(mode="json"),
        "media": to_media_payload(media),
    }
