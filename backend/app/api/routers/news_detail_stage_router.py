"""详情页分阶段接口（v0.9）：让前端「哪个模块好了先展示哪块」。

背景：原来的 `/news/{id}/detail` 是一个大聚合，正文抓取 + 两次模型调用全部串行，
首屏要等十几秒。这里把同一个页面拆成五个可以独立完成的阶段，前端并发请求：

| 阶段 | 端点 | 大致耗时 | 少等什么 |
| --- | --- | --- | --- |
| 身份 | `GET /news/{id}/overview` | 几十毫秒 | 标题、机构、分类、摘要立刻上屏 |
| 原文地址 | `GET /news/{id}/source` | 1~3s（出网） | 右侧窗口先占位，解析完再挂 iframe |
| 标题/摘要翻译 | `GET /news/{id}/translation` | 2~8s（模型） | 先显示英文标题，中文到了原地替换 |
| 正文与译文 | `GET /news/{id}/content` | 1~15s（出网 + 模型） | 左栏先给骨架，正文好了再铺满 |
| 站内解读 | `GET /news/{id}/insight` | 3~15s（模型） | 解读块单独 loading，不挡其他模块 |

解读依赖正文与摘要，前端在「正文阶段结束」后再请求它（不是并行），避免重复抓页面。
每个端点都接受 `refresh=true`：绕过缓存重抓 / 重翻 / 重算，供「重新解析」按钮使用。
"""

from fastapi import APIRouter, HTTPException, Query

from app.api.schemas.news_schemas import (
    ArticleContentStageOut,
    ArticleSourceOut,
    InsightOut,
    NewsOverviewOut,
    TranslationOut,
)
from app.domain.models.news_article import NewsArticle
from app.services.news.article_resolver_service import resolve_article
from app.services.news.stages.article_content_stage import build_content
from app.services.news.stages.article_insight_stage import build_insight
from app.services.news.stages.article_overview_stage import build_overview
from app.services.news.stages.article_source_stage import build_source
from app.services.news.stages.article_translation_stage import build_translation

router = APIRouter(prefix="/news", tags=["news-detail-stages"])


def _require_article(article_id: str) -> NewsArticle:
    article = resolve_article(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="未找到该条新闻")
    return article


@router.get("/{article_id}/overview", response_model=NewsOverviewOut)
def read_article_overview(article_id: str) -> NewsOverviewOut:
    return NewsOverviewOut(**build_overview(_require_article(article_id)))


@router.get("/{article_id}/source", response_model=ArticleSourceOut)
def read_article_source(article_id: str) -> ArticleSourceOut:
    return ArticleSourceOut(**build_source(_require_article(article_id)))


@router.get("/{article_id}/translation", response_model=TranslationOut)
def read_article_translation(
    article_id: str, refresh: bool = Query(default=False)
) -> TranslationOut:
    return TranslationOut(**build_translation(_require_article(article_id), refresh=refresh))


@router.get("/{article_id}/content", response_model=ArticleContentStageOut)
def read_article_content(
    article_id: str, refresh: bool = Query(default=False)
) -> ArticleContentStageOut:
    # 正文地址必须是发布方真实地址：否则抓到的只是聚合器中转页的样板文案
    article = _require_article(article_id)
    source = build_source(article)
    return ArticleContentStageOut(**build_content(article, source["url"], refresh=refresh))


@router.get("/{article_id}/insight", response_model=InsightOut)
def read_article_insight(
    article_id: str, refresh: bool = Query(default=False)
) -> InsightOut:
    article = _require_article(article_id)
    source = build_source(article)
    return InsightOut(**build_insight(article, source["url"], refresh=refresh))
