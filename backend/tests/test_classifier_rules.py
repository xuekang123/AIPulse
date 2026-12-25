"""规则层的纯函数测试：分类打标、摘要诚实化、外链质量闸门，不依赖网络。"""

from datetime import datetime, timezone

import pytest

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.services.digest.digest_summary_service import build_rule_based_narrative
from app.services.news.news_classifier_service import (
    build_news_article,
    detect_categories,
    excerpt_of,
    is_ai_related,
    is_interview_like,
)
from app.tools.raw_news_item import RawNewsItem


def _item(title: str, summary: str = "", kind: SourceKind = SourceKind.NEWS_MEDIA, url: str = "https://example.com/a") -> RawNewsItem:
    return RawNewsItem(
        title=title,
        url=url,
        source_name="测试源",
        source_kind=kind,
        published_at=datetime.now(timezone.utc),
        summary=summary,
        language="en",
    )


def test_excerpt_strips_html_and_boilerplate():
    raw = "点击查看原文> <p>OpenAI 发布了新模型。</p><p>官方称成本下降 40%。</p>"
    cleaned = excerpt_of(raw)
    assert "点击查看原文" not in cleaned
    assert "<p>" not in cleaned
    assert cleaned.startswith("OpenAI")


def test_ai_summary_is_never_filled_by_rules():
    """无模型时 ai_summary 必须为空、summary_mode=excerpt（D-01 的核心约束）。"""
    article = build_news_article(_item("OpenAI ships a new model", "details here"))
    assert article.ai_summary == ""
    assert article.summary_mode == "excerpt"
    assert article.raw_snippet


def test_non_ai_media_headline_is_filtered():
    item = _item("2026 年日本网络攻击受害数两倍多于 2025 年")
    assert is_ai_related(item, "other") is False


def test_company_headline_passes_ai_gate():
    item = _item("Anthropic 公布 Claude 新版本评测")
    assert is_ai_related(item, "anthropic") is True


def test_community_item_without_external_link_is_rejected():
    item = _item(
        "Ask HN: what do you think about LLM agents",
        kind=SourceKind.COMMUNITY,
        url="https://news.ycombinator.com/item?id=1",
    )
    assert is_ai_related(item, "other") is False


def test_interview_requires_title_semantics():
    assert is_interview_like(_item("Opening an OpenAI office in Canada")) is False
    assert is_interview_like(_item("A conversation with Dario Amodei on scaling")) is True


def test_product_keywords_no_longer_swallow_everything():
    """泛词（agent/app/launch）已从「产品与功能」移除，模型发布稿不应被误判为产品上线。"""
    categories = detect_categories("Anthropic releases Claude Opus 5.6 with new benchmark records", "")
    assert categories[0] is NewsCategory.MODEL_RELEASE


def test_funding_news_goes_to_business_category():
    categories = detect_categories("AI startup raises $300M series C at $5B valuation", "")
    assert categories[0] is NewsCategory.FUNDING_BUSINESS


def test_rule_based_narrative_never_invents_language_majority():
    """语言结论必须来自统计：样本不足时明确写「样本不足」，不能凭空断言（D-09）。"""
    narrative = build_rule_based_narrative([], [], [], news_window_hours=24)
    assert "暂无可用动态" in narrative.headline
    assert "近 24 小时收录 0 条" in narrative.overview


@pytest.mark.parametrize("hours", [24, 48, 72])
def test_official_window_is_reported_honestly(hours):
    narrative = build_rule_based_narrative([], [], [], news_window_hours=24, official_window_hours=hours)
    assert f"官方博客回溯 {hours} 小时" in narrative.overview
