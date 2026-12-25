"""LLM 通道：支持 OpenAI 兼容协议与本地 Ollama，并在运行期真实探测可用性。

设计原则：**不可用就明确返回不可用**。调用方据此决定「用模型写摘要」还是「如实标注规则摘录」，
绝不把原文截断伪装成 AI 摘要。
"""

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

from app.core.logging_config import get_logger
from app.core.settings import get_settings

logger = get_logger(__name__)

_PROBE_TTL = timedelta(minutes=5)


@dataclass(frozen=True)
class LlmStatus:
    available: bool
    provider: str  # openai | ollama | none
    model_label: str  # 供前端展示，如 openai:gpt-4o-mini / ollama:qwen2.5:7b / rule-based
    reason: str = ""


_cached_status: LlmStatus | None = None
_cached_at: datetime | None = None
# 最近一次调用失败的原因（供上层写进降级说明，例如「模型输出被截断」）
_last_error: str = ""


def last_completion_error() -> str:
    return _last_error


def reset_llm_probe_cache() -> None:
    """改过配置（界面保存 / 测试连接）后必须清缓存，否则 5 分钟内还在用旧结论。"""
    global _cached_status, _cached_at, _last_error
    _cached_status, _cached_at, _last_error = None, None, ""


def _probe_ollama(base_url: str) -> tuple[bool, str]:
    try:
        with httpx.Client(timeout=3.0) as client:
            response = client.get(f"{base_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            payload = response.json()
    except Exception as error:  # noqa: BLE001
        return False, f"Ollama 未响应（{type(error).__name__}）"
    models = [item.get("name", "") for item in payload.get("models", [])]
    if not models:
        return False, "Ollama 已启动但没有已下载模型"
    return True, ""


def resolve_llm_status(force: bool = False) -> LlmStatus:
    """真实探测一次模型可用性，结果缓存 5 分钟，避免每次请求都打模型服务。"""
    global _cached_status, _cached_at
    now = datetime.now(timezone.utc)
    if not force and _cached_status is not None and _cached_at and now - _cached_at < _PROBE_TTL:
        return _cached_status

    settings = get_settings()
    provider = settings.llm_provider
    status: LlmStatus

    if provider == "none":
        status = LlmStatus(False, "none", "rule-based", "配置为关闭模型（AI_PULSE_LLM_PROVIDER=none）")
    elif provider in {"openai", "auto"} and settings.llm_api_key:
        status = LlmStatus(True, "openai", f"openai:{settings.llm_model}")
    elif provider in {"ollama", "auto"}:
        ok, reason = _probe_ollama(settings.ollama_base_url)
        status = (
            LlmStatus(True, "ollama", f"ollama:{settings.ollama_model}")
            if ok
            else LlmStatus(False, "none", "rule-based", reason)
        )
    else:
        status = LlmStatus(False, "none", "rule-based", "未配置 AI_PULSE_LLM_API_KEY，且本机无可用 Ollama")

    _cached_status, _cached_at = status, now
    return status


def is_llm_configured() -> bool:
    return resolve_llm_status().available


def active_model_label() -> str:
    status = resolve_llm_status()
    return status.model_label if status.available else "rule-based"


def llm_status_dict() -> dict:
    status = resolve_llm_status()
    return {
        "llm_ready": status.available,
        "llm_provider": status.provider,
        "llm_model": status.model_label,
        "llm_note": status.reason,
    }


def _openai_chat(system_prompt: str, user_prompt: str, temperature: float, max_tokens: int) -> str | None:
    settings = get_settings()
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.llm_model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
        response = client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
    choice = (data.get("choices") or [{}])[0]
    content = ((choice.get("message") or {}).get("content") or "").strip()
    if not content:
        # 推理型模型（如 deepseek 系列）会先花掉预算在推理上，预算不够时正文返回空串。
        # 这里如实抛出原因，交由上层加倍重试或降级，而不是把空串当成「模型没话说」。
        finish = choice.get("finish_reason") or "unknown"
        raise RuntimeError(f"模型返回空内容（finish_reason={finish}，max_tokens={max_tokens} 可能偏小）")
    return content


def _ollama_chat(system_prompt: str, user_prompt: str, temperature: float, max_tokens: int) -> str | None:
    settings = get_settings()
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "options": {"temperature": temperature, "num_predict": max_tokens},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
        response = client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
    return (data.get("message") or {}).get("content", "").strip() or None


def chat_completion(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 1400,
) -> str | None:
    """统一入口：模型不可用或调用失败时返回 None，调用方必须自行降级。

    空输出会自动加倍 `max_tokens` 重试一次：推理型模型容易把预算花在推理上，
    正文变成空串，看起来像「模型没回答」，其实是预算不够。
    """
    global _last_error
    status = resolve_llm_status()
    if not status.available:
        _last_error = status.reason or "模型不可用"
        return None

    budget = max_tokens
    for attempt in range(2):
        try:
            if status.provider == "openai":
                return _openai_chat(system_prompt, user_prompt, temperature, budget)
            if status.provider == "ollama":
                return _ollama_chat(system_prompt, user_prompt, temperature, budget)
        except Exception as error:  # noqa: BLE001 - 模型失败不能阻断流水线
            _last_error = f"{type(error).__name__}: {error}"
            logger.warning("LLM call failed (%s, attempt=%d): %s", status.provider, attempt + 1, error)
            if attempt == 0:
                budget = min(budget * 2, 4000)
                continue
            return None
    return None


def parse_json_block(raw: str | None) -> dict | list | None:
    """模型常把 JSON 包在 ```json 代码块或解释文字里，这里做一次稳健抽取。"""
    if not raw:
        return None
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    candidate = fenced.group(1) if fenced else raw
    candidate = candidate.strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start, end = candidate.find(opener), candidate.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(candidate[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


def test_connection(
    *,
    provider: str,
    base_url: str,
    model: str,
    api_key: str | None,
    ollama_base_url: str,
    timeout_seconds: float = 20.0,
) -> dict:
    """用「最小一次真实调用」验证配置能不能用，供界面上的「测试连接」按钮调用。

    返回结构固定：{ok, provider, model, latency_ms, sample, error}。
    错误信息里不会出现 key（异常文本来自 httpx，不含请求头）。
    """
    started = time.monotonic()

    def _fail(message: str) -> dict:
        return {
            "ok": False,
            "provider": provider,
            "model": model,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "sample": "",
            "error": message,
        }

    if provider == "none":
        return _fail("provider=none：已显式关闭模型，不会生成 AI 摘要")
    if provider == "ollama":
        try:
            with httpx.Client(timeout=min(timeout_seconds, 8.0)) as client:
                tags = client.get(f"{ollama_base_url.rstrip('/')}/api/tags")
                tags.raise_for_status()
                available = [item.get("name", "") for item in tags.json().get("models", [])]
                if not available:
                    return _fail("Ollama 已启动但没有已下载模型，先执行 ollama pull <model>")
                response = client.post(
                    f"{ollama_base_url.rstrip('/')}/api/chat",
                    json={
                        "model": model or available[0],
                        "stream": False,
                        "options": {"num_predict": 16},
                        "messages": [{"role": "user", "content": "只回复两个字：可用"}],
                    },
                )
                response.raise_for_status()
                content = ((response.json().get("message") or {}).get("content") or "").strip()
        except Exception as error:  # noqa: BLE001
            return _fail(f"Ollama 连接失败：{type(error).__name__}: {error}")
        return {
            "ok": True,
            "provider": "ollama",
            "model": model or available[0],
            "latency_ms": int((time.monotonic() - started) * 1000),
            "sample": content[:60],
            "error": "",
        }

    # openai 兼容
    if not api_key:
        return _fail("缺少 API Key（也可以改成本机 Ollama）")
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "max_tokens": 16,
                    "messages": [{"role": "user", "content": "只回复两个字：可用"}],
                },
            )
            response.raise_for_status()
            payload = response.json()
        content = (payload["choices"][0]["message"]["content"] or "").strip()
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        hint = {
            401: "Key 无效或已失效",
            403: "Key 没有该模型权限",
            404: "base_url 或模型名不对",
            429: "触发限流或额度用尽",
        }.get(status, "服务端返回错误")
        return _fail(f"HTTP {status}：{hint}")
    except Exception as error:  # noqa: BLE001
        return _fail(f"连接失败：{type(error).__name__}: {error}")
    return {
        "ok": True,
        "provider": "openai",
        "model": model,
        "latency_ms": int((time.monotonic() - started) * 1000),
        "sample": content[:60],
        "error": "",
    }
