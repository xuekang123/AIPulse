"""日报规则叙述：要点必须用中文标题，翻译不可用时退回原文而不是编造。

对应本轮反馈「英文标题要翻译」：日报要点是用户第一眼看到的内容，
规则模式下它直接把新闻标题拼进要点，所以标题必须先过翻译链路。
"""

import uuid
from datetime import datetime, timezone

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.repositories.article_enrichment_repository import TranslationRecord
from app.services.digest.digest_summary_service import build_rule_based_narrative


def _article(title: str) -> NewsArticle:
    return NewsArticle(
        id=uuid.uuid4().hex,
        title=title,
        url=f"https://digest-test.example.test/{uuid.uuid4().hex}",
        source_name="Digest Test",
        source_kind=SourceKind.NEWS_MEDIA,
        company_key="openai",
        category=NewsCategory.MODEL_RELEASE,
        published_at=datetime.now(timezone.utc),
        raw_snippet="OpenAI ships something new.",
        importance_score=90,
    )


def test_rule_takeaway_uses_chinese_title(monkeypatch):
    article = _article("OpenAI ships a new agent runtime")
    monkeypatch.setattr(
        "app.services.translation.translation_service.translate_article",
        lambda article_id, title, summary, force=False: TranslationRecord(
            article_id=article_id,
            title_zh="OpenAI 发布新的智能体运行时",
            summary_zh="",
            source="llm",
        ),
    )

    narrative = build_rule_based_narrative([article], [], [])

    assert any("OpenAI 发布新的智能体运行时" in item for item in narrative.key_takeaways)
    assert all("OpenAI ships a new agent runtime" not in item for item in narrative.key_takeaways)


def test_rule_takeaway_falls_back_to_original_title_when_translation_fails(monkeypatch):
    article = _article("OpenAI ships a new agent runtime")

    def _boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr("app.services.translation.translation_service.translate_article", _boom)

    narrative = build_rule_based_narrative([article], [], [])

    # 翻译挂了也要出日报，但绝不伪造中文标题
    assert narrative.key_takeaways
    assert "OpenAI ships a new agent runtime" in narrative.key_takeaways[0]
