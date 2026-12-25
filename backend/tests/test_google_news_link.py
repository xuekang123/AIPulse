"""Google News 中转链接解析的单测：不发真实网络请求。"""

import json
import threading
import time

import httpx
import pytest

from app.services.content import content_extraction_service as content_service
from app.tools import google_news_link_tool as link_tool


def setup_function() -> None:
    link_tool.clear_resolve_cache()


def test_detects_google_news_article_links_only():
    assert link_tool.is_google_news_link("https://news.google.com/rss/articles/CBMiabc?oc=5")
    assert not link_tool.is_google_news_link("https://news.google.com/")
    assert not link_tool.is_google_news_link("https://finance.yahoo.com/news/x.html")


def test_boilerplate_text_is_rejected_as_content():
    text = "Comprehensive up-to-date news coverage, aggregated from sources all over the world by Google News."
    assert content_service._is_google_news_boilerplate(text)
    real = "Anthropic 的估值已经超过 Meta。" * 60
    assert not content_service._is_google_news_boilerplate(real)


def test_resolve_returns_publisher_url(monkeypatch):
    page = (
        '<html data-n-a-id="CBMiabc" data-n-a-sg="SIG123" data-n-a-ts="1798209767"></html>'
    )

    class FakeResponse:
        def __init__(self, text: str, status_code: int = 200):
            self.text = text
            self.status_code = status_code

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url):
            return FakeResponse(page)

        def post(self, url, data=None):
            return FakeResponse(')]}\'\n\n[["wrb.fr","Fbv4je","[\\"garturlres\\",\\"https://finance.yahoo.com/news/anthropic-1.html\\"]"]]')

    monkeypatch.setattr(link_tool.httpx, "Client", FakeClient)
    resolved = link_tool.resolve_google_news_link("https://news.google.com/rss/articles/CBMiabc?oc=5")
    assert resolved == "https://finance.yahoo.com/news/anthropic-1.html"


def test_resolve_failure_is_cached_briefly(monkeypatch):
    """失败只短缓存：同一次打开不要重复撞墙，但也不能把瞬时故障冻结几小时。"""
    calls: list[str] = []

    def boom(url):
        calls.append(url)
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(link_tool, "_resolve_once", boom)
    url = "https://news.google.com/rss/articles/CBMifail?oc=5"
    assert link_tool.resolve_google_news_link(url) == ""
    assert link_tool.resolve_google_news_link(url) == ""  # 命中失败缓存，不再重试
    assert len(calls) == 1

    # 失败 TTL 必须远小于成功 TTL，否则一次抖动会让这篇文章「永久解析不出来」
    assert link_tool._FAILURE_TTL_SECONDS <= 300
    assert link_tool._FAILURE_TTL_SECONDS < link_tool._CACHE_TTL_SECONDS


def test_concurrent_resolve_hits_google_once(monkeypatch):
    """详情页会并发请求「原文地址」与「正文」，同一链接只允许真正出网一次。"""
    calls: list[str] = []

    def slow(url):
        calls.append(url)
        time.sleep(0.2)
        return "https://example.com/real-article"

    monkeypatch.setattr(link_tool, "_resolve_once", slow)
    url = "https://news.google.com/rss/articles/CBMidup?oc=5"
    results: list[str] = []

    def worker() -> None:
        results.append(link_tool.resolve_google_news_link(url))

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results == ["https://example.com/real-article"] * 4
    assert len(calls) == 1


def test_non_google_link_is_passthrough():
    assert link_tool.resolve_google_news_link("https://openai.com/index/x") == ""


def test_rpc_body_wraps_escaped_payload_in_string():
    """回归：f.req 里的 garturlreq 必须是一个「被转义并加引号的字符串」，少了引号会被 Google 判 400。"""
    payload = link_tool._rpc_body("ID1", "SIG1", "1798209767")["f.req"]
    head, tail = '[[["Fbv4je","', '",null,"generic"]]]'
    assert payload.startswith(head) and payload.endswith(tail)
    inner = payload[len(head) : -len(tail)]
    decoded = json.loads(f'"{inner}"')  # 反转义后应是合法 JSON 数组
    parsed = json.loads(decoded)
    assert parsed[0] == "garturlreq"
    assert parsed[-1] == ["ID1", 1798209767, "SIG1"] or "ID1" in decoded


def test_article_scope_drops_navigation_menu():
    nav_blob = "Home News Finance Sports More News Sign in " * 20
    body = "Anthropic closed the session at a record high. " * 6
    other = "Meta trades at a far lower multiple of sales. " * 6
    html = (
        f"<html><body><nav><p>{nav_blob}</p></nav>"
        f"<article><p>{body}</p><p>{other}</p></article></body></html>"
    )
    text = content_service.extract_paragraphs(html)
    assert "Home News" not in text
    assert "Anthropic closed the session" in text
