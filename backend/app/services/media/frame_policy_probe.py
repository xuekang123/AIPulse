"""探测站点是否允许被 iframe 内嵌：读一次响应头里的 X-Frame-Options / CSP frame-ancestors。

为什么要在服务端做：跨域 iframe 被拒时浏览器不给任何可读信号（不报错、不触发 error、
读到的是空文档），前端只能靠超时或用户点「显示空白？」来兜底，首屏就会留一整屏灰白。
服务端读响应头是确定性的，能提前把 `can_embed=False` 交给前端直接渲染收缩说明卡。

成本控制：按 host 缓存结论（默认 6 小时），一次 HEAD 请求、超时 4 秒；
探测失败（超时/证书/5xx）一律返回 None，交回前端「先试内嵌再降级」的老路径，不影响可用性。
"""

import threading
import time

import httpx

_CACHE_TTL_SECONDS = 6 * 60 * 60
_PROBE_TIMEOUT_SECONDS = 4.0

# host -> (过期时间戳, 是否允许内嵌)
_cache: dict[str, tuple[float, bool | None]] = {}
_lock = threading.Lock()


def _parse_x_frame_options(value: str) -> bool | None:
    """DENY / SAMEORIGIN 都等于「不允许被本站内嵌」。"""
    lowered = (value or "").strip().lower()
    if not lowered:
        return None
    if lowered.startswith("allow-from"):  # 已废弃，按允许处理
        return True
    return False


def _parse_csp_frame_ancestors(value: str) -> bool | None:
    """frame-ancestors 里出现 '*' 才可能允许第三方内嵌。"""
    lowered = (value or "").lower()
    if "frame-ancestors" not in lowered:
        return None
    directive = lowered.split("frame-ancestors", 1)[1].strip()
    for stop in (";",):
        directive = directive.split(stop, 1)[0]
    sources = directive.split()
    if not sources:
        return None
    return any(src == "*" or src == "https:*" or src == "http:" or src == "https:" for src in sources)


def _probe_once(url: str) -> bool | None:
    try:
        with httpx.Client(
            timeout=_PROBE_TIMEOUT_SECONDS,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; AI-Pulse/0.6 embed-probe)"},
        ) as client:
            response = client.head(url)
            if response.status_code >= 400:  # 有些站点不支持 HEAD，退一次 GET
                response = client.get(url)
    except Exception:
        return None

    header_xfo = response.headers.get("x-frame-options")
    verdict_xfo = _parse_x_frame_options(header_xfo or "")
    if verdict_xfo is False:
        return False

    # CSP 既可能是强制策略，也可能是 Report-Only（不拦但会报）；Report-Only 不算禁止
    csp_enforced = response.headers.get("content-security-policy")
    verdict_csp = _parse_csp_frame_ancestors(csp_enforced or "")
    if verdict_csp is False:
        return False
    if verdict_xfo is True or verdict_csp is True:
        return True
    return True  # 没有声明禁止策略，按可内嵌处理（仍保留前端超时兜底）


def probe_frame_policy(url: str, host: str, use_cache: bool = True) -> bool | None:
    """返回 True=看起来允许内嵌、False=声明禁止、None=探测失败（交给前端兜底）。"""
    key = (host or "").lower()
    if not key:
        return None
    now = time.time()
    if use_cache:
        with _lock:
            cached = _cache.get(key)
        if cached and cached[0] > now:
            return cached[1]

    verdict = _probe_once(url)
    # 失败（None）只缓存 2 分钟：进程刚启动时 DNS/TLS 冷启动容易超时，
    # 若按 6 小时缓存会把「暂时探测失败」固化成长期结论。
    ttl = _CACHE_TTL_SECONDS if verdict is not None else 120
    with _lock:
        _cache[key] = (now + ttl, verdict)
    return verdict


def reset_frame_policy_cache() -> None:
    """测试用：清空 host 级缓存。"""
    with _lock:
        _cache.clear()
