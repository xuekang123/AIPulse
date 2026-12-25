"""内嵌策略探测的单元测试：只测响应头解析与缓存，不发真实网络请求。"""

from app.services.media import frame_policy_probe as probe


def setup_function() -> None:
    probe.reset_frame_policy_cache()


def test_x_frame_options_deny_and_sameorigin_are_blocked():
    assert probe._parse_x_frame_options("DENY") is False
    assert probe._parse_x_frame_options("sameorigin") is False
    assert probe._parse_x_frame_options("ALLOW-FROM https://example.com") is True
    assert probe._parse_x_frame_options("") is None


def test_csp_frame_ancestors_star_allows_self_blocks():
    assert probe._parse_csp_frame_ancestors("frame-ancestors *") is True
    assert probe._parse_csp_frame_ancestors("default-src 'self'; frame-ancestors 'self'") is False
    assert probe._parse_csp_frame_ancestors("default-src 'self'") is None


def test_probe_caches_verdict_per_host(monkeypatch):
    calls: list[str] = []

    def fake_probe(url: str):
        calls.append(url)
        return False

    monkeypatch.setattr(probe, "_probe_once", fake_probe)

    assert probe.probe_frame_policy("https://a.example/x", "a.example") is False
    assert probe.probe_frame_policy("https://a.example/y", "a.example") is False
    assert calls == ["https://a.example/x"]  # 第二次命中缓存，不再发请求

    assert probe.probe_frame_policy("https://a.example/z", "a.example", use_cache=False) is False
    assert len(calls) == 2


def test_probe_failure_returns_none_and_is_not_fatal(monkeypatch):
    monkeypatch.setattr(probe, "_probe_once", lambda url: None)
    assert probe.probe_frame_policy("https://b.example/x", "b.example") is None


def test_detect_media_marks_blocked_web_host(monkeypatch):
    from app.services.media import media_embed_service

    monkeypatch.setattr(media_embed_service, "probe_frame_policy", lambda url, host: False)
    info = media_embed_service.detect_media("https://latent.space/p/some-post/")
    assert info.kind == "web"
    assert info.can_embed is False
    assert "内嵌" in info.note
