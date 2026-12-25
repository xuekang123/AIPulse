"""LLM 配置的本地持久化（界面可改的那一份，优先级高于 .env）。

为什么要单独存一份：
- `.env` 是部署配置，普通用户不该为了换个模型去改文件再重启；
- 但 key 也不能放浏览器（localStorage / cookie 都会被脚本读到），所以只存后端。

安全约束（实现即承诺，改动请同步更新这里）：
1. 落盘只在 `backend/var/llm_settings.json`，该目录不进 git；
2. Windows 上用 DPAPI（当前用户作用域）加密 key，换机器/换账户无法解密；
   非 Windows 或 DPAPI 不可用时降级为明文，但把文件权限收紧到 0600，并在接口里
   如实返回 `key_protection`，不谎称「已加密」；
3. 对外的任何响应只给掩码（`sk-…abcd`），**绝不返回原文**；
4. 任何日志、异常信息都不打印 key。
"""

from __future__ import annotations

import base64
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.logging_config import get_logger
from app.core.settings import get_settings

logger = get_logger(__name__)

CONFIG_FILENAME = "llm_settings.json"
_DPAPI_AVAILABLE = sys.platform == "win32"


# --- DPAPI：Windows 当前用户作用域的对称加密 ---------------------------------
def _dpapi_protect(plain: str) -> str | None:
    if not _DPAPI_AVAILABLE:
        return None
    try:
        import ctypes
        import ctypes.wintypes as wintypes

        class DataBlob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        raw = plain.encode("utf-8")
        buffer = ctypes.create_string_buffer(raw, len(raw))
        blob_in = DataBlob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        blob_out = DataBlob()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(blob_in), "ai-pulse", None, None, None, 0x1, ctypes.byref(blob_out)
        )
        if not ok:
            return None
        try:
            encrypted = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
        return base64.b64encode(encrypted).decode("ascii")
    except Exception as error:  # noqa: BLE001 - 加密失败必须降级，不能阻塞保存
        logger.warning("DPAPI 加密不可用，降级为文件权限保护：%s", type(error).__name__)
        return None


def _dpapi_unprotect(token: str) -> str | None:
    if not _DPAPI_AVAILABLE:
        return None
    try:
        import ctypes
        import ctypes.wintypes as wintypes

        class DataBlob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        raw = base64.b64decode(token)
        buffer = ctypes.create_string_buffer(raw, len(raw))
        blob_in = DataBlob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        blob_out = DataBlob()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out)
        )
        if not ok:
            return None
        try:
            decrypted = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
        return decrypted.decode("utf-8")
    except Exception:  # noqa: BLE001 - 解密失败按「没有 key」处理，让用户重新填
        return None


# --- 文件读写 ---------------------------------------------------------------
def _config_path() -> Path:
    """默认 var/llm_settings.json；测试可用 AI_PULSE_LLM_SETTINGS_PATH 指到临时目录。"""
    settings = get_settings()
    configured = getattr(settings, "llm_settings_path", None)
    if configured:
        return Path(configured)
    return Path(settings.sqlite_path).parent / CONFIG_FILENAME


def _tighten_permissions(path: Path) -> None:
    """尽力收紧文件权限：POSIX 0600；Windows 交给 DPAPI + 目录非共享。"""
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_saved_config() -> dict[str, Any]:
    """读取磁盘配置并解密 key；文件缺失或损坏时返回空字典，不抛异常。"""
    path = _config_path()
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        logger.warning("LLM 配置文件不可读，已忽略：%s", type(error).__name__)
        return {}
    if not isinstance(payload, dict):
        return {}

    key = ""
    if payload.get("api_key_protected"):
        key = _dpapi_unprotect(str(payload["api_key_protected"])) or ""
    elif payload.get("api_key"):
        key = str(payload["api_key"])
    payload["api_key"] = key
    return payload


def save_saved_config(config: dict[str, Any]) -> Path:
    """写入磁盘（key 走 DPAPI 加密）；返回落盘路径，路径本身不含 key。"""
    path = _config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    api_key = str(config.get("api_key") or "")
    record: dict[str, Any] = {
        "provider": config.get("provider"),
        "base_url": config.get("base_url"),
        "model": config.get("model"),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if api_key:
        protected = _dpapi_protect(api_key)
        if protected:
            record["api_key_protected"] = protected
            record["key_protection"] = "dpapi"
        else:
            record["api_key"] = api_key
            record["key_protection"] = "file-permissions"
    else:
        record["key_protection"] = "none"

    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    _tighten_permissions(path)
    return path


def mask_key(api_key: str | None) -> str:
    """掩码规则：保留前 3 位与后 4 位，长度不足 12 位则整体隐藏。"""
    if not api_key:
        return ""
    if len(api_key) < 12:
        return "•" * len(api_key)
    return f"{api_key[:3]}…{api_key[-4:]}"


def key_protection_label() -> str:
    """当前磁盘上 key 的保护方式（用于界面如实展示）。"""
    payload = load_saved_config()
    protection = payload.get("key_protection") or ("none" if not payload else "file-permissions")
    return {
        "dpapi": "系统级加密（Windows DPAPI，仅当前用户可解密）",
        "file-permissions": "本地文件（权限 0600，仅当前用户可读）",
        "none": "未保存密钥",
    }.get(str(protection), "本地文件")


_BASELINE: dict[str, str | None] | None = None


def _baseline(settings) -> dict[str, str | None]:
    """记住「.env / 环境变量」那一层的原始值，界面配置只在它之上覆盖。"""
    global _BASELINE
    if _BASELINE is None:
        _BASELINE = {
            "provider": settings.llm_provider,
            "base_url": settings.llm_base_url,
            "model": settings.llm_model,
            "api_key": settings.llm_api_key,
        }
    return _BASELINE


def apply_saved_config_to_settings() -> None:
    """把磁盘配置覆盖到运行期 Settings 上，并清掉模型探测缓存。

    覆盖规则：界面保存过的字段优先；没保存过（或清空了）就回落到 .env / 环境变量。
    清 key 的场景必须真的清掉内存里的旧值，否则「点了清除但摘要还在走模型」。
    """
    settings = get_settings()
    baseline = _baseline(settings)
    payload = load_saved_config()

    saved_key = str(payload.get("api_key") or "") if payload else ""
    settings.llm_provider = str(payload.get("provider") or baseline["provider"])
    settings.llm_base_url = str(payload.get("base_url") or baseline["base_url"])
    settings.llm_model = str(payload.get("model") or baseline["model"])
    settings.llm_api_key = saved_key or baseline["api_key"]

    from app.tools import llm_completion_tool

    llm_completion_tool.reset_llm_probe_cache()
    if payload:
        logger.info(
            "已加载界面保存的模型配置：provider=%s model=%s key=%s",
            settings.llm_provider,
            settings.llm_model,
            "已配置" if settings.llm_api_key else "未配置",
        )
