"""Google News 可达性探测：通了才启用这条通道，避免每天白等一个超时。

三种模式（AI_PULSE_GOOGLE_NEWS_MODE）：
- auto：启动后首次使用时探测一次，结果缓存 10 分钟
- on：强制启用（已确认网络可达）
- off：强制关闭
"""

from datetime import datetime, timedelta, timezone

from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.domain.registry.source_catalog import GOOGLE_NEWS_RSS_SEARCH_URL
from app.tools.http_client_tool import describe_network_error, get_with_egress_fallback

logger = get_logger(__name__)

_PROBE_TTL = timedelta(minutes=10)
_PROBE_TIMEOUT_SECONDS = 8.0
_probe_result: tuple[bool, str] | None = None
_probed_at: datetime | None = None


def probe_google_news(force: bool = False) -> tuple[bool, str]:
    global _probe_result, _probed_at
    now = datetime.now(timezone.utc)
    if not force and _probe_result is not None and _probed_at and now - _probed_at < _PROBE_TTL:
        return _probe_result

    url = f"{GOOGLE_NEWS_RSS_SEARCH_URL}?q=OpenAI&hl=en-US&gl=US&ceid=US:en"
    try:
        # 与采集走同一条出口（配置代理 > 系统代理 > 直连），否则会出现
        # 「浏览器能打开 Google News，但这里探测超时、通道被判定未启用」的错配
        response = get_with_egress_fallback(url, timeout=_PROBE_TIMEOUT_SECONDS)
        ok = "<rss" in response.text[:400].lower()
        result = (ok, "" if ok else "返回内容不是 RSS")
    except Exception as error:  # noqa: BLE001
        result = (False, describe_network_error(url, error)[:120])

    _probe_result, _probed_at = result, now
    logger.info("google news probe: %s (%s)", "reachable" if result[0] else "unreachable", result[1] or "ok")
    return result


def is_google_news_enabled() -> bool:
    mode = get_settings().google_news_mode.lower()
    if mode == "off":
        return False
    if mode == "on":
        return True
    reachable, _ = probe_google_news()
    return reachable


def google_news_status() -> dict:
    enabled = is_google_news_enabled()
    reachable, reason = probe_google_news()
    return {
        "google_news_enabled": enabled,
        "google_news_reachable": reachable,
        "google_news_note": "" if reachable else reason,
    }
