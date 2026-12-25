"""模型配置的领域服务：把「磁盘上存的 / .env 里的 / 运行时探测到的」合成一份可展示的状态。

设计上只做三件事：读状态（永不返回 key 原文）、保存（校验 + 落盘 + 热应用）、
测试连通性（最小真实调用）。校验规则集中在这里，路由层不重复判断。
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from app.core import llm_config_store
from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.tools import llm_completion_tool

logger = get_logger(__name__)

ALLOWED_PROVIDERS = ("auto", "openai", "ollama", "none")


class SettingsValidationError(ValueError):
    """配置校验失败：路由层翻译成 422。"""


def _validate_base_url(raw: str) -> str:
    value = raw.strip().rstrip("/")
    if not value:
        raise SettingsValidationError("base_url 不能为空")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise SettingsValidationError("base_url 必须是 http(s):// 开头的完整地址")
    if parsed.username or parsed.password:
        raise SettingsValidationError("不要把 key 写进 URL，请填到 API Key 输入框")
    return value


def _validate_model(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise SettingsValidationError("模型名不能为空")
    if len(value) > 80 or any(char.isspace() for char in value):
        raise SettingsValidationError("模型名不合法（不允许空格，最长 80 字符）")
    return value


def _validate_api_key(raw: str) -> str:
    value = raw.strip()
    if len(value) > 512 or any(char.isspace() for char in value):
        raise SettingsValidationError("API Key 不合法（不允许空格，最长 512 字符）")
    return value


def describe_llm_settings() -> dict[str, Any]:
    """当前模型配置（脱敏）：key 只出现掩码，另附保护方式与存储文件名。"""
    settings = get_settings()
    saved = llm_config_store.load_saved_config()
    env_key = getattr(settings, "llm_api_key", None) or ""
    saved_key = str(saved.get("api_key") or "")
    effective_key = saved_key or env_key
    source = "saved" if saved_key else ("env" if env_key else "none")

    return {
        "provider": settings.llm_provider,
        "base_url": settings.llm_base_url,
        "model": settings.llm_model,
        "ollama_base_url": settings.ollama_base_url,
        "has_api_key": bool(effective_key),
        "api_key_masked": llm_config_store.mask_key(effective_key),
        "api_key_source": source,
        "key_protection": llm_config_store.key_protection_label(),
        "storage_file": llm_config_store.CONFIG_FILENAME,
        "updated_at": saved.get("updated_at"),
        **llm_completion_tool.llm_status_dict(),
    }


def save_llm_settings(payload: dict[str, Any]) -> dict[str, Any]:
    """保存配置：校验 → 合并（未传的字段保留原值）→ 落盘 → 立即热应用。"""
    provider = str(payload.get("provider") or "").strip().lower()
    current = llm_config_store.load_saved_config()
    settings = get_settings()
    if not provider:
        # 只改某一项（比如只清 key）时不必重复传 provider
        provider = str(current.get("provider") or settings.llm_provider)
    if provider not in ALLOWED_PROVIDERS:
        raise SettingsValidationError(f"provider 只能是 {' / '.join(ALLOWED_PROVIDERS)}")

    base_url = _validate_base_url(str(payload.get("base_url") or current.get("base_url") or settings.llm_base_url))
    model = _validate_model(str(payload.get("model") or current.get("model") or settings.llm_model))

    incoming_key = payload.get("api_key")
    clear_key = bool(payload.get("clear_api_key"))
    if clear_key:
        api_key = ""
    elif incoming_key is None or incoming_key == "":
        # 空字符串表示「不修改」：前端拿不到原文，不能要求每次重填
        api_key = str(current.get("api_key") or "")
    else:
        api_key = _validate_api_key(str(incoming_key))

    llm_config_store.save_saved_config(
        {"provider": provider, "base_url": base_url, "model": model, "api_key": api_key}
    )
    llm_config_store.apply_saved_config_to_settings()
    logger.info("模型配置已更新：provider=%s model=%s key=%s", provider, model, "有" if api_key else "无")
    return describe_llm_settings()


def test_llm_settings(payload: dict[str, Any]) -> dict[str, Any]:
    """测试连通性：允许用「表单里还没保存的值」试，不写盘。"""
    settings = get_settings()
    current = llm_config_store.load_saved_config()
    provider = str(payload.get("provider") or settings.llm_provider).strip().lower()
    if provider not in ALLOWED_PROVIDERS:
        raise SettingsValidationError(f"provider 只能是 {' / '.join(ALLOWED_PROVIDERS)}")
    if provider == "auto":
        # auto 的含义是「有 key 走远程、没 key 探 Ollama」，测试时按同样规则落到具体 provider
        provider = "openai" if (payload.get("api_key") or current.get("api_key") or settings.llm_api_key) else "ollama"

    base_url = _validate_base_url(str(payload.get("base_url") or current.get("base_url") or settings.llm_base_url))
    model = _validate_model(str(payload.get("model") or current.get("model") or settings.llm_model))
    raw_key = payload.get("api_key")
    api_key = (
        _validate_api_key(str(raw_key))
        if raw_key
        else str(current.get("api_key") or settings.llm_api_key or "")
    )
    if provider == "ollama" and model == settings.llm_model:
        # Ollama 用不上 OpenAI 的默认模型名，回落到本地默认
        model = settings.ollama_model

    return llm_completion_tool.test_connection(
        provider=provider,
        base_url=base_url,
        model=model,
        api_key=api_key,
        ollama_base_url=settings.ollama_base_url,
    )
