"""正文分块与按需翻译的契约测试：只测切分与缓存语义，不联网。

详情页把整篇正文切成若干段，首屏只预翻前几段，其余在用户滚动时按索引续翻。
这里锁定三件容易回归的事：
1. 切分不能丢字（拼回去必须等于原文）；
2. 段落短于阈值时要合并，避免几百个碎片段导致请求次数爆炸；
3. 缓存以 text_hash 为准，原文变了旧译文要失效；命中缓存不再出网。
"""

import pytest

from app.services.translation import content_chunk_service


@pytest.fixture()
def sample_article():
    from datetime import datetime, timezone

    from app.domain.enums.source_kind import SourceKind
    from app.domain.models.news_article import NewsArticle

    return NewsArticle(
        id="chunk-article-1",
        title="A long interview",
        url="https://example.com/long-interview",
        source_name="Example News",
        source_kind=SourceKind.NEWS_MEDIA,
        company_key="openai",
        published_at=datetime.now(timezone.utc),
        raw_snippet="snippet",
    )


def test_split_content_keeps_every_paragraph():
    paragraphs = [f"Paragraph {i} " + "word " * 40 for i in range(12)]
    text = "\n\n".join(paragraphs)

    chunks = content_chunk_service.split_content(text)

    assert len(chunks) > 1
    joined = "".join(chunk.strip() for chunk in chunks)
    assert "".join(text.split()) == "".join(joined.split())
    assert all(len(chunk) <= content_chunk_service.CHUNK_SIZE * 2 for chunk in chunks)


def test_split_content_merges_short_paragraphs():
    text = "\n\n".join(["Short line." for _ in range(20)])
    chunks = content_chunk_service.split_content(text)

    # 20 条极短段落应被合并成远少于 20 段
    assert len(chunks) < 10
    assert all(chunk.strip() for chunk in chunks)


def test_describe_content_reports_metadata_without_network(sample_article):
    text = "\n\n".join(["Sentence number " + str(i) + ". " * 20 for i in range(6)])

    described = content_chunk_service.describe_content(sample_article.id, text)

    assert described["chunk_count"] == len(described["chunks"])
    assert described["chunk_size"] == content_chunk_service.CHUNK_SIZE
    assert described["cached"] == {}
    assert described["text_hash"] == content_chunk_service.content_hash(text)


def test_translate_chunks_reuses_cache_and_invalidates_on_text_change(sample_article, monkeypatch):
    saved: dict[tuple[str, int, str], object] = {}

    def fake_get(article_id, text_hash):
        return {
            index: record
            for (aid, index, th), record in saved.items()
            if aid == article_id and th == text_hash
        }

    def fake_save(record):
        saved.setdefault((record.article_id, record.chunk_index, record.text_hash), record)

    monkeypatch.setattr(content_chunk_service, "get_content_chunks", fake_get)
    monkeypatch.setattr(content_chunk_service, "save_content_chunk", fake_save)
    monkeypatch.setattr(content_chunk_service, "needs_translation", lambda text: True)

    calls: list[str] = []

    def fake_translate(chunk, max_chars=None):
        calls.append(chunk)
        return f"译文{len(calls)}", "", "llm"

    monkeypatch.setattr(content_chunk_service, "translate_long_text", fake_translate)

    text = "First paragraph about models. " * 30 + "\n\n" + "Second paragraph about chips. " * 30
    described = content_chunk_service.describe_content(sample_article.id, text)
    assert len(described["chunks"]) >= 2

    first = content_chunk_service.translate_chunks(sample_article.id, text, [0, 1])
    assert [item.text_zh for item in first] == ["译文1", "译文2"]
    assert len(calls) == 2

    # 第二次请求同一段：命中缓存，不再出网
    again = content_chunk_service.translate_chunks(sample_article.id, text, [0])
    assert again[0].text_zh == "译文1"
    assert len(calls) == 2

    # 原文变了：hash 不同，旧译文不能再用
    changed = text + "\n\n新增段落。"
    assert content_chunk_service.describe_content(sample_article.id, changed)["cached"] == {}
