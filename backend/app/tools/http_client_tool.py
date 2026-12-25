"""统一 HTTP 客户端：集中处理超时、UA、代理出口、GitHub Token，避免每个抓取器各写一套。

出口策略见 `egress_proxy_tool`：优先走配置/系统代理，网络层失败时再退回直连重试一次。
这样「浏览器能打开、后端抓不到」的域名（Hugging Face、Google News 等）也能拿到内容，
而直连可用、代理反而失败的域名（例如 openai.com 的 RSS）不会因为代理而整条挂掉。
"""

from contextlib import contextmanager
from typing import Iterator

import httpx

from app.core.settings import get_settings
from app.tools.egress_proxy_tool import resolve_proxy_url

# 这些异常与「走哪条出口」有关，值得换一条线路重试；HTTP 4xx/5xx 与出口无关，不重试
_EGRESS_ERRORS = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    httpx.RemoteProtocolError,
)


@contextmanager
def create_http_client(with_github_auth: bool = False, proxy: str | None = None) -> Iterator[httpx.Client]:
    """proxy=None 表示按出口策略自动决定；proxy="" 表示强制直连。"""
    settings = get_settings()
    headers = {
        "User-Agent": settings.http_user_agent,
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
    }
    if with_github_auth:
        headers["Accept"] = "application/vnd.github+json"
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"
    effective_proxy = resolve_proxy_url() if proxy is None else proxy
    client = httpx.Client(
        timeout=settings.http_timeout_seconds,
        headers=headers,
        follow_redirects=True,
        proxy=effective_proxy or None,
        # 不让环境变量里的代理再叠一层，出口只由上面的策略决定
        trust_env=False,
    )
    try:
        yield client
    finally:
        client.close()


def get_with_egress_fallback(
    url: str,
    *,
    params: dict | None = None,
    headers: dict | None = None,
    method: str = "GET",
    timeout: float | None = None,
    with_github_auth: bool = False,
) -> httpx.Response:
    """先按策略出口请求，网络层失败再换另一条出口重试一次；都失败则抛出最后一次错误。"""
    primary = resolve_proxy_url()
    plan: list[str] = [primary, ""] if primary else [""]
    last_error: Exception | None = None
    for proxy in plan:
        try:
            with create_http_client(with_github_auth=with_github_auth, proxy=proxy) as client:
                response = client.request(method, url, params=params, headers=headers, timeout=timeout)
                response.raise_for_status()
                return response
        except httpx.HTTPStatusError:
            raise  # 站点明确回 4xx/5xx，换出口也救不回来，直接把原因交出去
        except _EGRESS_ERRORS as error:
            last_error = error
            continue
    assert last_error is not None
    raise last_error


def describe_network_error(url: str, error: Exception) -> str:
    """把网络异常翻成「人话 + 下一步」，数据源状态页直接展示这段。"""
    host = url.split("//", 1)[-1].split("/", 1)[0]
    if isinstance(error, (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.TimeoutException)):
        return (
            f"{host} 连接超时：该域名在当前网络下不可达，且没有可用代理出口。"
            "可在 backend/.env 配置 AI_PULSE_HTTP_PROXY（如 http://127.0.0.1:10090）后重试"
        )
    if isinstance(error, httpx.ConnectError):
        return f"{host} 连接被拒绝或 DNS 解析失败（{type(error).__name__}），通常是该域名被网络策略阻断"
    if isinstance(error, httpx.HTTPStatusError):
        return f"{host} 返回 HTTP {error.response.status_code}，站点侧拒绝（可能是反爬或需要登录）"
    return f"{host} 请求失败（{type(error).__name__}: {str(error)[:120]}）"
