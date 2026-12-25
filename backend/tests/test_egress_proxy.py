"""出口代理与「换线路重试」的单测：不发真实网络请求。"""

from contextlib import contextmanager

import httpx
import pytest

from app.tools import egress_proxy_tool as proxy_tool
from app.tools import http_client_tool


def setup_function() -> None:
    proxy_tool.clear_proxy_cache()


def test_normalize_accepts_host_port_and_scheme_pairs():
    assert proxy_tool._normalize("127.0.0.1:10090") == "http://127.0.0.1:10090"
    assert proxy_tool._normalize("http://10.0.0.2:8080") == "http://10.0.0.2:8080"
    assert proxy_tool._normalize("http=a:1;https=b:2") == "http://b:2"
    assert proxy_tool._normalize("") == ""


def test_env_proxy_wins_over_system(monkeypatch):
    monkeypatch.setenv("AI_PULSE_HTTP_PROXY", "127.0.0.1:7890")
    monkeypatch.setattr(proxy_tool, "system_proxy_url", lambda: "http://127.0.0.1:10090")
    assert proxy_tool.resolve_proxy_url(force_refresh=True) == "http://127.0.0.1:7890"


def test_system_proxy_used_when_env_missing(monkeypatch):
    monkeypatch.delenv("AI_PULSE_HTTP_PROXY", raising=False)
    monkeypatch.setattr(proxy_tool, "system_proxy_url", lambda: "http://127.0.0.1:10090")
    assert proxy_tool.resolve_proxy_url(force_refresh=True) == "http://127.0.0.1:10090"


def test_direct_when_nothing_configured(monkeypatch):
    monkeypatch.delenv("AI_PULSE_HTTP_PROXY", raising=False)
    monkeypatch.setattr(proxy_tool, "system_proxy_url", lambda: "")
    assert proxy_tool.resolve_proxy_url(force_refresh=True) == ""


def test_fallback_retries_direct_when_proxy_fails(monkeypatch):
    monkeypatch.setattr(proxy_tool, "system_proxy_url", lambda: "http://127.0.0.1:10090")
    proxy_tool.clear_proxy_cache()
    tried: list[str] = []

    @contextmanager
    def fake_client(with_github_auth: bool = False, proxy: str | None = None):
        tried.append(proxy or "")
        if proxy:
            raise httpx.ConnectError("proxy refused")
        yield httpx.Client(base_url="https://example.test")

    monkeypatch.setattr(http_client_tool, "create_http_client", fake_client)
    monkeypatch.setattr(
        httpx.Client,
        "request",
        lambda self, *args, **kwargs: httpx.Response(200, content=b"<rss/>", request=httpx.Request("GET", "https://example.test/")),
    )

    response = http_client_tool.get_with_egress_fallback("https://example.test/feed")
    assert response.status_code == 200
    assert tried == ["http://127.0.0.1:10090", ""]  # 先代理、失败后直连


def test_describe_network_error_is_actionable():
    message = http_client_tool.describe_network_error(
        "https://huggingface.co/blog/feed.xml", httpx.ConnectTimeout("timed out")
    )
    assert "huggingface.co" in message
    assert "AI_PULSE_HTTP_PROXY" in message
