"""Google News 中转链接解析：把 news.google.com/rss/articles/CBMi... 换成真正的原文地址。

为什么必须有这一步：Google News 的 RSS 给的不是发布方链接，而是一个中转页。
直接抓这个中转页只会拿到 98 个字符的样板文案（"Comprehensive up-to-date news coverage…"），
于是详情页左侧的正文译文是空的，右侧 iframe 打开的也只是 Google 的跳转壳。

解析方法（Google 现行方案，2024 之后的新格式）：中转页 HTML 里带
`data-n-a-id` / `data-n-a-sg`（签名）/ `data-n-a-ts`（时间戳），拿这三个值
POST `/_/DotsSplashUi/data/batchexecute`（RPC：Fbv4je）就能换回真实 URL。

成本控制：结果按链接缓存 6 小时（进程内），解析失败返回空串，调用方退回原链接，
不会因为解析失败而让详情页整块 500。
"""

import re
import threading
import time
from urllib.parse import urlparse

import httpx

from app.core.logging_config import get_logger
from app.tools.egress_proxy_tool import resolve_proxy_url

logger = get_logger(__name__)

_GOOGLE_NEWS_HOSTS = {"news.google.com", "news.google.com.hk"}
_BATCHEXECUTE_URL = "https://news.google.com/_/DotsSplashUi/data/batchexecute"
_CACHE_TTL_SECONDS = 6 * 60 * 60
# 失败只记 60 秒：Google 偶发 400 / 网络抖动不该让同一篇文章「永久解析不出来」
_FAILURE_TTL_SECONDS = 60
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
_ID_PATTERN = re.compile(r'data-n-a-id="([^"]+)"')
_SIG_PATTERN = re.compile(r'data-n-a-sg="([^"]+)"')
_TS_PATTERN = re.compile(r'data-n-a-ts="([^"]+)"')
_URL_PATTERN = re.compile(r'https?://[^\\"\s]+')

_cache: dict[str, tuple[float, str]] = {}


def is_google_news_link(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host in _GOOGLE_NEWS_HOSTS and "/articles/" in url


def _client(proxy: str) -> httpx.Client:
    return httpx.Client(
        timeout=20.0,
        follow_redirects=True,
        headers={"User-Agent": _UA},
        proxy=proxy or None,
        trust_env=False,
    )


def _rpc_body(article_id: str, signature: str, timestamp: str) -> dict:
    inner = (
        '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
        '"X","X",1,[2,3,4,8],1,0,"X",0,0,null,0],'
        f'"{article_id}",{timestamp},"{signature}"]'
    )
    payload = f'[[["Fbv4je","{inner.replace(chr(34), chr(92) + chr(34))}",null,"generic"]]]'
    return {"f.req": payload}


def _resolve_once(url: str) -> str:
    # 必须走与采集相同的出口：news.google.com 直连会超时，这里漏掉代理就会「解析失败」
    proxy = resolve_proxy_url()
    attempts = [proxy, ""] if proxy else [""]
    last_error: Exception | None = None
    text = ""
    for candidate in attempts:
        try:
            with _client(candidate) as client:
                page = client.get(url).text
            article_id = _ID_PATTERN.search(page)
            signature = _SIG_PATTERN.search(page)
            timestamp = _TS_PATTERN.search(page)
            if not (article_id and signature and timestamp):
                return ""
            # 关键：换一个不带 cookie 的客户端去 POST。带着中转页种下的 cookie 调
            # batchexecute 会被拒成 400，必须用干净会话。
            with _client(candidate) as rpc_client:
                response = rpc_client.post(
                    _BATCHEXECUTE_URL,
                    data=_rpc_body(article_id.group(1), signature.group(1), timestamp.group(1)),
                )
            if response.status_code >= 400:
                logger.info("google news batchexecute %s: %s", response.status_code, url[:80])
                return ""
            text = response.text
            break
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError) as error:
            last_error = error
            continue
    else:
        if last_error:
            raise last_error
        return ""

    for candidate_url in _URL_PATTERN.findall(text):
        if "google.com" in candidate_url or "gstatic.com" in candidate_url:
            continue
        return candidate_url
    return ""

    for candidate_url in _URL_PATTERN.findall(text):
        if "google.com" in candidate_url or "gstatic.com" in candidate_url:
            continue
        return candidate_url
    return ""


#: 同一链接的单飞锁：详情页会并发请求「原文地址」和「正文」两个阶段，
#: 两个阶段都要解析同一条链接，不加锁就会同时打两次 batchexecute（其中一次常被拒成 400）
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(url: str) -> threading.Lock:
    with _locks_guard:
        lock = _locks.get(url)
        if lock is None:
            lock = threading.Lock()
            _locks[url] = lock
        return lock


def resolve_google_news_link(url: str, use_cache: bool = True) -> str:
    """返回发布方真实 URL；不是 Google News 链接或解析失败时返回空串。

    缓存策略刻意不对称：**成功**缓存 6 小时（链接到文章的映射是稳定的），
    **失败**只缓存 60 秒——Google 偶发 400、代理抖动都是瞬时的，
    若把失败也存 6 小时，这篇文章就「永久解析不出来」，用户只能重启服务。
    """
    if not is_google_news_link(url):
        return ""

    if use_cache:
        cached = _cache.get(url)
        if cached and cached[0] > time.time():
            return cached[1]

    with _lock_for(url):
        # 等锁期间别的线程可能已经解析好：再查一次缓存，避免重复出网
        if use_cache:
            cached = _cache.get(url)
            if cached and cached[0] > time.time():
                return cached[1]

        try:
            resolved = _resolve_once(url)
        except Exception as error:  # noqa: BLE001 - 解析失败只降级，不影响详情页
            logger.info("google news resolve failed: %s (%s)", url[:80], type(error).__name__)
            resolved = ""

        ttl = _CACHE_TTL_SECONDS if resolved else _FAILURE_TTL_SECONDS
        _cache[url] = (time.time() + ttl, resolved)
        return resolved


def clear_resolve_cache() -> None:
    _cache.clear()
