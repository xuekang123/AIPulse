"""条目身份一致性：upsert 冲突时要回报库里真实 id，日报快照里的旧 id 也要能回到当前行。

这三条用例对应一个真实踩过的坑：本轮新抓的条目带新 uuid，数据库却按 URL 去重保留旧 id，
日报快照把内存 id 存了下来 → 详情页 404、翻译缓存对不上。用例用 example.test 域名，
并在结束时清掉自己写的数据，不污染本地演示库。
"""

import uuid
from datetime import datetime, timezone

import pytest

from app.domain.enums.news_category import NewsCategory
from app.domain.enums.source_kind import SourceKind
from app.domain.models.news_article import NewsArticle
from app.repositories.news_article_repository import (
    get_article,
    get_article_by_url,
    upsert_articles,
)
from app.repositories.sqlite_database import connect, initialize_database
from app.services.news.article_resolver_service import resolve_article

TEST_HOST = "identity-test.example.test"


@pytest.fixture()
def cleanup_articles():
    initialize_database()
    yield
    with connect() as connection:
        connection.execute("DELETE FROM news_articles WHERE url LIKE ?", (f"%{TEST_HOST}%",))


def _make_article(url: str, title: str = "示例条目") -> NewsArticle:
    return NewsArticle(
        id=uuid.uuid4().hex,
        title=title,
        url=url,
        source_name="Identity Test",
        source_kind=SourceKind.NEWS_MEDIA,
        company_key="openai",
        category=NewsCategory.INDUSTRY_VIEW,
        published_at=datetime.now(timezone.utc),
    )


def test_upsert_returns_canonical_id_for_existing_url(cleanup_articles):
    url = f"https://{TEST_HOST}/same-story"
    first = _make_article(url)
    upsert_articles([first])

    second = _make_article(url, title="示例条目（重抓）")
    result = upsert_articles([second])

    assert result.updated == 1
    # 第二次的对象带新 uuid，但库里仍是第一条那一行
    assert result.id_by_url[second.url] == first.id
    assert get_article(second.id) is None
    assert get_article(first.id) is not None


def test_get_article_by_url_resolves_current_row(cleanup_articles):
    url = f"https://{TEST_HOST}/by-url"
    article = _make_article(url)
    upsert_articles([article])

    found = get_article_by_url(url)

    assert found is not None
    assert found.id == article.id


def test_resolve_article_falls_back_to_snapshot_url(cleanup_articles, monkeypatch):
    url = f"https://{TEST_HOST}/snapshot-only"
    article = _make_article(url)
    upsert_articles([article])

    stale_id = uuid.uuid4().hex
    monkeypatch.setattr(
        "app.services.news.article_resolver_service.find_article_url_in_snapshots",
        lambda article_id: url if article_id == stale_id else None,
    )

    resolved = resolve_article(stale_id)

    assert resolved is not None
    assert resolved.id == article.id
    assert resolve_article("不存在的条目") is None
