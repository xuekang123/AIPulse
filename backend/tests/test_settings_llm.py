"""模型配置接口的安全与契约测试：key 只出掩码、校验生效、清除真的生效。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core import llm_config_store
from app.core.settings import get_settings
from app.tools import llm_completion_tool

FAKE_KEY = "sk-abcdefghijklmnop1234"


@pytest.fixture()
def isolated_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """把配置文件指到临时目录，并复原运行期 Settings 与探测缓存。"""
    settings = get_settings()
    store_path = tmp_path / "llm_settings.json"
    monkeypatch.setattr(settings, "llm_settings_path", store_path, raising=False)
    monkeypatch.setattr(llm_config_store, "_BASELINE", None, raising=False)
    original = {
        "llm_provider": settings.llm_provider,
        "llm_base_url": settings.llm_base_url,
        "llm_model": settings.llm_model,
        "llm_api_key": settings.llm_api_key,
    }
    try:
        yield store_path
    finally:
        for field, value in original.items():
            setattr(settings, field, value)
        monkeypatch.setattr(llm_config_store, "_BASELINE", None, raising=False)
        llm_completion_tool.reset_llm_probe_cache()


def test_get_llm_settings_never_returns_key(client, isolated_store):
    response = client.get("/api/settings/llm")
    assert response.status_code == 200
    payload = response.json()
    assert "api_key" not in payload
    assert payload["api_key_masked"] == ""
    assert payload["has_api_key"] is False


def test_save_masks_key_and_encrypts_at_rest(client, isolated_store):
    response = client.put(
        "/api/settings/llm",
        json={"provider": "openai", "base_url": "https://api.example.com/v1", "model": "demo-model", "api_key": FAKE_KEY},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["has_api_key"] is True
    assert payload["api_key_masked"].startswith("sk-")
    assert FAKE_KEY not in json.dumps(payload, ensure_ascii=False)

    raw = isolated_store.read_text(encoding="utf-8")
    assert FAKE_KEY not in raw, "密钥不得以明文落盘"
    assert "api_key_masked" not in raw


def test_save_validates_provider_url_and_key(client, isolated_store):
    assert client.put("/api/settings/llm", json={"provider": "unknown"}).status_code == 422
    bad_url = client.put("/api/settings/llm", json={"provider": "openai", "base_url": "ftp://x"})
    assert bad_url.status_code == 422
    creds_in_url = client.put(
        "/api/settings/llm", json={"provider": "openai", "base_url": "https://user:pass@api.example.com/v1"}
    )
    assert creds_in_url.status_code == 422
    assert "URL" in creds_in_url.json()["detail"]


def test_clear_api_key_really_clears(client, isolated_store):
    client.put("/api/settings/llm", json={"provider": "openai", "model": "demo-model", "api_key": FAKE_KEY})
    cleared = client.put("/api/settings/llm", json={"clear_api_key": True})
    assert cleared.status_code == 200
    assert cleared.json()["has_api_key"] is False
    assert cleared.json()["api_key_masked"] == ""


def test_test_endpoint_without_key_fails_fast_and_does_not_echo(client, isolated_store):
    response = client.post(
        "/api/settings/llm/test",
        json={"provider": "openai", "base_url": "https://api.example.com/v1", "model": "demo-model", "api_key": ""},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is False
    assert "API Key" in payload["error"]
    assert FAKE_KEY not in json.dumps(payload, ensure_ascii=False)
