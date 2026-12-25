"""出口代理解析：让后端进程和浏览器走同一条外网线路。

为什么需要这一层：本机浏览器能打开 Hugging Face / Google News，是因为 Windows 的
「Internet 选项」里配了系统代理（例如 127.0.0.1:10090，由抓娃娃类工具写入）；
但 Python 进程默认既不读注册表、也不读系统代理，于是直连被墙的域名只会 ConnectTimeout，
界面上就表现为「Hugging Face 官方 · 抓取失败」「Google News 通道未启用」。

优先级（从高到低）：
1. `AI_PULSE_HTTP_PROXY` / backend/.env 里的 `http_proxy`
2. Windows 系统代理（ProxyEnable=1 时的 ProxyServer）
3. 直连（返回空串）

结果缓存 60 秒：用户中途开关代理，最迟一分钟后生效，不必重启后端。
"""

import os
import sys
import time

from app.core.logging_config import get_logger

logger = get_logger(__name__)

_CACHE_TTL_SECONDS = 60
_cached: tuple[float, str] | None = None


def _normalize(server: str) -> str:
    """注册表里的 ProxyServer 可能是 127.0.0.1:10090，也可能是 http=a:1;https=b:2。"""
    server = (server or "").strip()
    if not server:
        return ""
    if "=" in server:
        pairs = {}
        for chunk in server.split(";"):
            if "=" in chunk:
                scheme, value = chunk.split("=", 1)
                pairs[scheme.strip().lower()] = value.strip()
        server = pairs.get("https") or pairs.get("http") or ""
    if not server:
        return ""
    return server if server.startswith("http") else f"http://{server}"


def system_proxy_url() -> str:
    """读 Windows 系统代理；非 Windows 或未启用时返回空串。"""
    if sys.platform != "win32":
        return ""
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            enabled = winreg.QueryValueEx(key, "ProxyEnable")[0]
            if not enabled:
                return ""
            server = winreg.QueryValueEx(key, "ProxyServer")[0]
    except OSError:
        return ""
    return _normalize(str(server))


def resolve_proxy_url(force_refresh: bool = False) -> str:
    """当前应使用的代理地址；返回空串表示直连。"""
    global _cached
    now = time.time()
    if not force_refresh and _cached and now < _cached[0]:
        return _cached[1]

    from app.core.settings import get_settings

    configured = (get_settings().http_proxy or "").strip() or (os.environ.get("AI_PULSE_HTTP_PROXY") or "").strip()
    if configured:
        proxy = _normalize(configured)
        source = "env"
    else:
        proxy = system_proxy_url()
        source = "system" if proxy else "direct"

    _cached = (now + _CACHE_TTL_SECONDS, proxy)
    logger.info("egress proxy: %s (%s)", proxy or "direct", source)
    return proxy


def clear_proxy_cache() -> None:
    """测试 / 手动刷新用。"""
    global _cached
    _cached = None
