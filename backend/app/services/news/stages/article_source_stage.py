"""详情页阶段二：解析「原文真正在哪」（Google News 之类聚合器的中转链接 → 发布方地址）。

为什么要独立成一个阶段：这一步要出网（中转页 + batchexecute 两次请求，1~3 秒），
如果和首屏绑在一起，标题也要跟着等。拆开后右侧「原文窗口」先占位，
解析完再挂 iframe，只重载一次、不闪。
"""

from app.api.mappers.media_mapper import to_media_payload
from app.domain.models.news_article import NewsArticle
from app.services.media.media_embed_service import detect_media
from app.tools.google_news_link_tool import is_google_news_link, resolve_google_news_link


def build_source(article: NewsArticle) -> dict:
    original_url = article.url
    if is_google_news_link(article.url):
        original_url = resolve_google_news_link(article.url) or article.url

    # 地址换了媒体类型就可能换（聚合页是 web，解析后可能是视频站）
    media = detect_media(original_url)
    return {
        "url": original_url,
        "is_aggregator_link": original_url != article.url,
        "resolve_failed": is_google_news_link(article.url) and original_url == article.url,
        "media": to_media_payload(media),
    }
