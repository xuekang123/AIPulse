"""领域模型 → API 模型：把配色、中文名等展示信息在服务端补齐，前端只做渲染。"""

from app.api.schemas.news_schemas import NewsArticleOut
from app.domain.models.news_article import NewsArticle


def to_news_article_out(article: NewsArticle) -> NewsArticleOut:
    return NewsArticleOut(**article.to_api_dict())
