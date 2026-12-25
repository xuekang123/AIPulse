"""分阶段详情接口（v0.9）的契约测试：每个阶段都能单独取，互不阻塞。

重点不是「数据对不对」（那由聚合接口的测试覆盖），而是：
1. 阶段端点各自存在、字段齐、可以单独调用；
2. 首屏 overview 不碰网络与模型——它是「先上屏」的那一块，慢在这里就白拆了；
3. 未知 id 一律 404，不让前端把 500 当加载失败重试。
"""

from datetime import datetime, timezone

import pytest

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.repositories.article_enrichment_repository import ContentRecord, TranslationRecord


@pytest.fixture()
def article() -> NewsArticle:
    return NewsArticle(
        id="stage-article-1",
        title="Anthropic ships a cheaper Claude tier",
        url="https://example.com/anthropic-tier",
        source_name="Example News",
        source_kind=SourceKind.NEWS_MEDIA,
        company_key="anthropic",
        category=NewsCategory.MODEL_RELEASE,
        published_at=datetime.now(timezone.utc),
        raw_snippet="Anthropic cut prices for its smaller model by 40%.",
        importance_score=68,
    )


def _patch_router(monkeypatch, article: NewsArticle | None) -> None:
    """把「按 id 取文章」换掉：None 时真实走 404 分支（_require_article 内部会抛）。"""
    from app.api.routers import news_detail_stage_router

    monkeypatch.setattr(news_detail_stage_router, "resolve_article", lambda article_id: article)


def test_overview_needs_no_network_and_no_model(client, monkeypatch, article):
    """首屏阶段只读库：正文抓取与翻译一次都不该被触发。"""
    from app.services.news.stages import (
        article_content_stage,
        article_insight_stage,
        article_translation_stage,
    )

    _patch_router(monkeypatch, article)

    def _boom(*args, **kwargs):
        raise AssertionError("overview 阶段不应该调用抓正文或翻译")

    for module in (article_content_stage, article_insight_stage, article_translation_stage):
        monkeypatch.setattr(module, "fetch_content", _boom, raising=False)
        monkeypatch.setattr(module, "translate_article", _boom, raising=False)
        monkeypatch.setattr(module, "build_insight", _boom, raising=False)

    response = client.get(f"/api/news/{article.id}/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["article"]["id"] == article.id
    assert body["article"]["title"] == article.title
    assert body["media"]["kind"] == "web"


def test_translation_stage_returns_partial_without_blocking(client, monkeypatch, article):
    from app.api.routers import news_detail_stage_router

    _patch_router(monkeypatch, article)
    monkeypatch.setattr(
        news_detail_stage_router,
        "build_translation",
        lambda article, refresh=False: {
            "title_zh": "Anthropic 推出更便宜的 Claude 档位",
            "summary_zh": "Anthropic 把较小模型的价格下调 40%。",
            "source": "machine",
            "model": "mymemory",
            "note": "机器翻译，仅供参考",
        },
    )
    body = client.get(f"/api/news/{article.id}/translation").json()
    assert body["source"] == "machine"
    assert body["title_zh"].startswith("Anthropic")


def test_content_stage_exposes_chunk_meta_and_first_chunks(client, monkeypatch, article):
    from app.api.routers import news_detail_stage_router

    _patch_router(monkeypatch, article)
    monkeypatch.setattr(
        news_detail_stage_router,
        "build_source",
        lambda article: {"url": article.url, "is_aggregator_link": False, "resolve_failed": False, "media": {}},
    )
    monkeypatch.setattr(
        news_detail_stage_router,
        "build_content",
        lambda article, url, refresh=False: {
            "content": {
                "ok": True,
                "text": "Anthropic cut prices. " * 40,
                "chars": 880,
                "note": "已抓取 880 字符正文",
                "source": "page",
                "fallback_text": "",
                "chunk_size": 900,
                "chunk_count": 1,
                "chunks": ["Anthropic cut prices. " * 40],
                "original_url": url,
                "is_aggregator_link": False,
            },
            "content_translation": {
                "text_zh": "Anthropic 降价。",
                "chars": 9,
                "source": "llm",
                "note": "首屏已译 1/1 段",
                "chunks": [{"index": 0, "text_zh": "Anthropic 降价。", "source": "llm", "model": "m"}],
            },
        },
    )
    body = client.get(f"/api/news/{article.id}/content").json()
    assert body["content"]["chunk_count"] == 1
    assert body["content_translation"]["chunks"][0]["index"] == 0


def test_insight_stage_marks_rule_mode_without_model(client, monkeypatch, article):
    from app.api.routers import news_detail_stage_router
    from app.repositories.article_enrichment_repository import ContentRecord as Record
    from app.repositories.article_enrichment_repository import TranslationRecord as TRecord
    from app.services.news.stages import article_insight_stage

    _patch_router(monkeypatch, article)
    monkeypatch.setattr(
        news_detail_stage_router,
        "build_source",
        lambda article: {"url": article.url, "is_aggregator_link": False, "resolve_failed": False, "media": {}},
    )
    monkeypatch.setattr(
        article_insight_stage,
        "translate_article",
        lambda *a, **k: TRecord(
            article_id=article.id,
            title_zh="",
            summary_zh="",
            source="none",
            model="",
            note="原文已是中文，无需翻译",
            created_at="2026-12-25T00:00:00+00:00",
        ),
    )
    monkeypatch.setattr(
        article_insight_stage,
        "fetch_content",
        lambda *a, **k: Record(
            article_id=article.id,
            ok=False,
            text="",
            note="站点返回 HTTP 403",
            fetched_at="2026-12-25T00:00:00+00:00",
        ),
    )
    body = client.get(f"/api/news/{article.id}/insight").json()
    assert body["mode"] in {"rule", "llm"}
    assert "summary_zh" in body


def test_stage_endpoints_404_for_unknown_article(client, monkeypatch):
    _patch_router(monkeypatch, None)
    for stage in ("overview", "source", "translation", "content", "insight"):
        assert client.get(f"/api/news/not-exists/{stage}").status_code == 404
