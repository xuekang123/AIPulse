"""日报前五条「最值得关注」+ 首页「近一个月最热」的核心逻辑测试（全程不联网）。

覆盖用户本轮验收点：
- 要点必须带「为什么值得关注」，且数量与要点一致；
- 同一事件的重复报道只保留一条（同一份基准测试被三家媒体各写一遍的场景）；
- 模型输出被截断时能自动加倍预算重试，仍失败才降级为规则排序并如实标注模式；
- 月度接口在没有 Star 快照时退回「日榜上榜次数」口径，而不是编一个涨星数。
"""

import uuid
from datetime import datetime, timedelta, timezone

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.services.digest import digest_summary_service
from app.services.highlights import monthly_highlight_service
from app.services.news.title_dedupe_service import pick_unique_articles


def _article(title: str, summary: str = "", score: int = 90, company: str = "openai") -> NewsArticle:
    return NewsArticle(
        id=uuid.uuid4().hex,
        title=title,
        url=f"https://dedupe-test.example.test/{uuid.uuid4().hex}",
        source_name="Dedupe Test",
        source_kind=SourceKind.NEWS_MEDIA,
        company_key=company,
        category=NewsCategory.MODEL_RELEASE,
        published_at=datetime.now(timezone.utc),
        raw_snippet=summary,
        ai_summary=summary,
        importance_score=score,
    )


def test_pick_unique_articles_merges_reworded_duplicates():
    articles = [
        _article("Google DeepMind benchmark: top AI agents still fail a third of everyday tasks"),
        _article("Google DeepMind's MultiVerse benchmark finds top AI agents fail about 30% of tasks"),
        _article("OpenAI ships a new agent runtime for developers"),
    ]

    picked = pick_unique_articles(articles, limit=5)

    assert len(picked) == 2
    assert picked[0].title.startswith("Google DeepMind benchmark")
    assert "OpenAI ships" in picked[1].title


def test_rule_narrative_reasons_align_with_takeaways(monkeypatch):
    monkeypatch.setattr(
        "app.services.translation.translation_service.translate_article",
        lambda article_id, title, summary, force=False: type(
            "Record",
            (),
            {"article_id": article_id, "title_zh": f"中文：{title}", "summary_zh": "", "source": "llm", "is_empty": False},
        )(),
    )
    news = [_article(f"OpenAI story {index} about runtime", score=90 - index) for index in range(6)]

    narrative = digest_summary_service.build_rule_based_narrative(news, [], [])

    assert narrative.rank_mode == "rule"
    assert len(narrative.key_takeaways) == len(narrative.takeaway_reasons)
    assert all("重要度" in reason for reason in narrative.takeaway_reasons)
    assert [ref.index for ref in narrative.takeaway_refs] == list(range(len(narrative.key_takeaways)))


def test_llm_narrative_retries_with_larger_budget_when_truncated(monkeypatch):
    calls: list[int] = []
    payload = (
        '{"headline":"模型头条","overview":"模型总览","takeaways":['
        '{"text":"要点一","why":"理由一","news_index":1}]}'
    )

    def _fake_completion(system_prompt, user_prompt, temperature=0.3, max_tokens=1400):
        calls.append(max_tokens)
        # 第一次模拟「输出被截断」：返回半截 JSON，解析必失败
        return '{"headline":"半截' if len(calls) == 1 else payload

    monkeypatch.setattr(digest_summary_service, "chat_completion", _fake_completion)
    monkeypatch.setattr(digest_summary_service, "active_model_label", lambda: "openai:test-model")
    news = [_article("OpenAI ships a new agent runtime", score=95)]

    narrative = digest_summary_service.compose_narrative(news, [], [])

    assert calls == [2600, 3800]
    assert narrative.rank_mode == "llm"
    assert narrative.model_label == "openai:test-model"
    assert narrative.key_takeaways == ["要点一"]
    assert narrative.takeaway_reasons == ["理由一"]
    assert narrative.takeaway_refs[0].kind == "news"


def test_monthly_highlights_falls_back_to_board_appearances(monkeypatch):
    article = _article("Anthropic revenue grew 1200 percent in nine months", score=98, company="anthropic")
    monkeypatch.setattr(monthly_highlight_service, "list_top_articles", lambda days, limit: [article])
    monkeypatch.setattr(monthly_highlight_service, "count_articles_in_days", lambda days: 12)
    monkeypatch.setattr(monthly_highlight_service, "count_by_dimension_in_days", lambda column, days, limit: [
        ("anthropic", 5)
    ])
    monkeypatch.setattr(monthly_highlight_service, "get_translation", lambda news_id: None)
    monkeypatch.setattr(monthly_highlight_service, "list_monthly_heat", lambda days, limit: [])
    monkeypatch.setattr(
        monthly_highlight_service,
        "list_board_appearances",
        lambda days, limit: [
            {
                "full_name": "owner/repo",
                "appearances": 3,
                "stars": 1200,
                "forks": 90,
                "language": "Python",
                "description": "demo",
                "html_url": "https://github.com/owner/repo",
            }
        ],
    )

    payload = monthly_highlight_service.build_monthly_highlights(30)

    assert payload.total_articles == 12
    assert payload.articles[0].rank == 1
    assert payload.repositories[0].basis == "board_appearance"
    assert payload.repositories[0].appearances == 3
    assert "日榜" in payload.repo_note
    assert "涨星最多" not in payload.summary


def test_monthly_highlight_article_age_text_is_fact_based():
    published = datetime.now(timezone.utc) - timedelta(days=3)
    assert "3 天前" in monthly_highlight_service._age_text(published)
