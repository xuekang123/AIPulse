"""条目身份解析：给一个 id，尽量返回库里当前那一行新闻。

为什么需要它：日报是把当日条目做成 JSON 快照落库的，快照里的 id 属于「当时那次抓取」。
如果之后同一 URL 被重新抓取、而对象 id 与库中旧行不同（历史版本遗留），快照里的 id
就对不上任何一行，详情页会直接 404。这里做两级兜底：

1. 直接按 id 取；
2. 取不到就在历史日报快照里找这个 id 对应的 URL，再按 URL 回到当前那一行。
"""

from app.core.logging_config import get_logger
from app.domain.models.news_article import NewsArticle
from app.repositories.daily_digest_repository import find_article_url_in_snapshots
from app.repositories.news_article_repository import get_article, get_article_by_url

logger = get_logger(__name__)


def resolve_article(article_id: str) -> NewsArticle | None:
    article = get_article(article_id)
    if article is not None:
        return article

    url = find_article_url_in_snapshots(article_id)
    if not url:
        return None

    article = get_article_by_url(url)
    if article is None:
        logger.info("snapshot id %s points to %s but the row is gone", article_id, url)
        return None
    logger.info("resolved snapshot id %s -> current id %s", article_id, article.id)
    return article
