"""RSS 全文兜底：站点页面被人机验证拦住时，改从该站 RSS 的 <description> 里取正文。

为什么需要：虎嗅、36 氪这类站点给浏览器和脚本返回的是阿里云 WAF 的滑块验证页
（实测 16KB、0 个正文段落），纯 HTTP 抓取拿不到任何正文；但它们的 RSS 里
`<description>` 往往是**整篇 HTML 全文**（实测虎嗅单条 5~15KB、含全部段落）。
这里在「页面抓取失败或被验证页拦截」时按文章 URL 回到对应 feed 找那一条，
取真实段落；找不到就如实返回空，绝不用验证页文案或标题凑正文。

缓存策略：feed XML 在内存里存 10 分钟（一份虎嗅 feed 约 500KB，同一批文章共用一份）。
"""

import re
from datetime import datetime, timedelta, timezone

import httpx

from app.core.logging_config import get_logger
from app.domain.registry.source_catalog import (
    INTERVIEW_FEED_SOURCES,
    MEDIA_FEED_SOURCES,
    OFFICIAL_FEED_SOURCES,
)
from app.tools.http_client_tool import get_with_egress_fallback

logger = get_logger(__name__)

_FEED_CACHE_TTL = timedelta(minutes=10)
_MIN_BODY_CHARS = 200
_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)

_ITEM = re.compile(r"(<(item|entry)[\s>][\s\S]*?</\2>)", re.IGNORECASE)
_LINK_TEXT = re.compile(r"<link[^>]*>([\s\S]*?)</link>", re.IGNORECASE)
_LINK_HREF = re.compile(r"<link[^>]+href=[\"']([^\"']+)[\"']", re.IGNORECASE)
_DESCRIPTION = re.compile(r"<description>([\s\S]*?)</description>", re.IGNORECASE)
_CONTENT_ENCODED = re.compile(r"<content:encoded>([\s\S]*?)</content:encoded>", re.IGNORECASE)
_CDATA = re.compile(r"<!\[CDATA\[([\s\S]*?)\]\]>")

# feed URL 缓存：source_name -> (抓取时间, xml)
_feed_cache: dict[str, tuple[datetime, str]] = {}


def _feed_url_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for source in (*OFFICIAL_FEED_SOURCES, *MEDIA_FEED_SOURCES, *INTERVIEW_FEED_SOURCES):
        mapping.setdefault(source.source_name, source.feed_url)
    return mapping


def _normalized(url: str) -> str:
    """URL 归一：去查询串与末尾斜杠、忽略 http/https 与 www，用于 feed 条目与文章对上。"""
    cleaned = url.strip().split("?")[0].split("#")[0].rstrip("/").lower()
    cleaned = cleaned.replace("https://", "").replace("http://", "")
    return cleaned[4:] if cleaned.startswith("www.") else cleaned


def _load_feed(feed_url: str) -> str:
    cached = _feed_cache.get(feed_url)
    now = datetime.now(timezone.utc)
    if cached and now - cached[0] < _FEED_CACHE_TTL:
        return cached[1]
    response = get_with_egress_fallback(
        feed_url,
        timeout=20.0,
        headers={"User-Agent": _BROWSER_UA, "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8"},
    )
    response.raise_for_status()
    xml = response.text
    _feed_cache[feed_url] = (now, xml)
    return xml


def _unwrap_cdata(fragment: str) -> str:
    match = _CDATA.search(fragment)
    return match.group(1) if match else fragment


def _item_link(item: str) -> str:
    text_link = _LINK_TEXT.search(item)
    if text_link and text_link.group(1).strip():
        return text_link.group(1).strip()
    href_link = _LINK_HREF.search(item)
    return href_link.group(1).strip() if href_link else ""


def _item_body_html(item: str) -> str:
    for pattern in (_CONTENT_ENCODED, _DESCRIPTION):
        match = pattern.search(item)
        if match:
            return _unwrap_cdata(match.group(1))
    return ""


def find_feed_body(source_name: str, article_url: str) -> tuple[str, str]:
    """返回（正文, 说明）。取不到时返回 ("", 原因)，调用方据此写降级文案。"""
    feed_url = _feed_url_map().get(source_name)
    if not feed_url:
        return "", f"「{source_name}」不在 RSS 目录里，没有 feed 全文可兜底"

    try:
        xml = _load_feed(feed_url)
    except httpx.HTTPError as error:
        return "", f"RSS 全文兜底失败（{type(error).__name__}）"
    except Exception as error:  # noqa: BLE001 - 兜底失败不能影响详情页
        logger.info("feed body fallback failed for %s: %s", feed_url, error)
        return "", f"RSS 全文兜底失败（{type(error).__name__}）"

    target = _normalized(article_url)
    for match in _ITEM.finditer(xml):
        item = match.group(0)
        if _normalized(_item_link(item)) != target:
            continue
        html = _item_body_html(item)
        if not html:
            return "", "RSS 里这一条只有标题与链接，没有全文"
        # 延迟导入：content_extraction_service 会反过来调用本模块
        from app.services.content.content_extraction_service import extract_paragraphs

        text = extract_paragraphs(html)
        if len(text) < _MIN_BODY_CHARS:
            return "", "RSS 里这一条只给了摘要，取不到全文"
        return text, f"正文取自该站 RSS 全文（{len(text)} 字符），因为原页面需要人机验证"
    return "", "该站 RSS 里已找不到这一条（可能已滚出 feed 窗口）"
