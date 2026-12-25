"""详情页接口契约测试：只测结构与降级语义，不联网。

正文抓取与机器翻译都会真实出网，测试里统一 monkeypatch 掉：
这类测试要保证的是「字段齐、来源标注诚实、失败不 500」，而不是第三方站点今天能不能通。
"""

import pytest

from app.repositories.article_enrichment_repository import ContentRecord, TranslationRecord
from app.services.insights.article_insight_service import extract_entities


@pytest.fixture()
def sample_article():
    from datetime import datetime, timezone

    from app.domain.enums.news_category import NewsCategory
    from app.domain.enums.source_kind import SourceKind
    from app.domain.models.news_article import NewsArticle

    return NewsArticle(
        id="test-article-1",
        title="OpenAI releases a new reasoning model with 30% lower cost",
        url="https://example.com/openai-model",
        source_name="Example News",
        source_kind=SourceKind.NEWS_MEDIA,
        company_key="openai",
        category=NewsCategory.MODEL_RELEASE,
        published_at=datetime.now(timezone.utc),
        raw_snippet="OpenAI said the new model cuts inference cost by 30% and ships to 1.2 million developers.",
        importance_score=72,
    )


def test_detail_contract_without_llm(client, monkeypatch, sample_article):
    """无模型时：翻译可降级、解读必须标注 rule、音视频字段齐全。"""
    from app.api.routers import news_router
    from app.services.news.stages import (
        article_content_stage,
        article_insight_stage,
        article_translation_stage,
    )

    monkeypatch.setattr(news_router, "resolve_article", lambda article_id: sample_article)
    # 阶段拆分后，翻译与正文各自在 stages/ 里调用；补丁打在真正被调用的模块上
    fake_translation = lambda *args, **kwargs: TranslationRecord(  # noqa: E731
        article_id=sample_article.id,
        title_zh="OpenAI 发布新的推理模型，成本降低 30%",
        summary_zh="OpenAI 表示新模型把推理成本降低 30%。",
        source="machine",
        model="mymemory",
        note="机器翻译，仅供参考",
        created_at="2026-12-25T00:00:00+00:00",
    )
    fake_content = lambda *args, **kwargs: ContentRecord(  # noqa: E731
        article_id=sample_article.id,
        ok=False,
        text="",
        note="站点返回 HTTP 403，正文抓取失败",
        fetched_at="2026-12-25T00:00:00+00:00",
    )
    for module in (article_translation_stage, article_insight_stage):
        monkeypatch.setattr(module, "translate_article", fake_translation)
    for module in (article_content_stage, article_insight_stage):
        monkeypatch.setattr(module, "fetch_content", fake_content)

    response = client.get(f"/api/news/{sample_article.id}/detail")
    assert response.status_code == 200
    body = response.json()

    assert body["article"]["id"] == sample_article.id
    assert body["translation"]["source"] == "machine"
    assert body["translation"]["title_zh"].startswith("OpenAI 发布")
    # 抓正文失败要如实透出，并退回 RSS 摘要而不是空着
    assert body["content"]["ok"] is False
    assert body["content"]["source"] == "rss"
    assert body["content"]["fallback_text"]
    # 没有模型时解读必须是 rule，且带上「不是 AI 解读」的说明
    assert body["insight"]["mode"] == "rule"
    assert body["insight"]["note"]
    assert body["insight"]["why_it_matters"] == ""
    assert body["media"]["kind"] == "web"


def test_detail_unknown_article_returns_404(client, monkeypatch):
    from app.api.routers import news_router

    monkeypatch.setattr(news_router, "resolve_article", lambda article_id: None)
    assert client.get("/api/news/not-exists/detail").status_code == 404


def test_media_detection_for_video_and_podcast():
    from app.services.media.media_embed_service import detect_media

    youtube = detect_media("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert youtube.kind == "video"
    assert youtube.embed_url == "https://www.youtube.com/embed/dQw4w9WgXcQ"
    # 不承诺转写：必须给出明确的能力说明
    assert youtube.transcript_supported is False
    assert youtube.transcript_note

    bilibili = detect_media("https://www.bilibili.com/video/BV1xx411c7mD")
    assert bilibili.kind == "video"
    assert "bvid=BV1xx411c7mD" in bilibili.embed_url

    spotify = detect_media("https://open.spotify.com/episode/abc123")
    assert spotify.kind == "podcast"
    assert spotify.embed_url.startswith("https://open.spotify.com/embed/episode/")

    apple = detect_media("https://podcasts.apple.com/us/podcast/foo/id123")
    assert apple.kind == "podcast"
    assert apple.can_embed is False


def test_extract_entities_picks_money_and_percent():
    entities = extract_entities(
        "OpenAI will spend $1.2 billion and cut prices by 30%. Anthropic also joined with Claude."
    )
    assert any("1.2" in item for item in entities["numbers"])
    assert any("30" in item for item in entities["numbers"])
    assert "OpenAI" in entities["companies"]


def test_batch_translation_endpoint_no_network(client, monkeypatch):
    """批量补译走「增量 + 有上限」的语义，空请求不该出网也不该报错。"""
    from app.api.routers import news_router

    def _boom(*args, **kwargs):  # 只要被调用就说明空请求还在翻，属于浪费
        raise AssertionError("空 ids 不应该触发翻译")

    monkeypatch.setattr(news_router, "translate_pending", _boom)
    response = client.post("/api/news/translations", json={"ids": []})
    assert response.status_code == 200
    assert response.json() == {"items": [], "pending": 0}


def test_github_repository_detail_unknown_returns_404(client):
    response = client.get("/api/github/repositories/definitely/not-in-list")
    assert response.status_code in {404}


def test_digest_takeaway_refs_shape(client):
    """日报要点必须带溯源下标；模型归纳的要点可以没有对应条目。"""
    response = client.get("/api/digest/latest")
    assert response.status_code == 200
    body = response.json()
    if not body:
        pytest.skip("尚无日报数据")
    assert "takeaway_refs" in body
    for ref in body["takeaway_refs"]:
        assert 0 <= ref["index"] < max(1, len(body["key_takeaways"]))
        assert ref["kind"] in {"news", "github"}
