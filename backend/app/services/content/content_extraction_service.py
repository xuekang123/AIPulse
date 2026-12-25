"""原文正文抽取：只抓 HTML 里的可见段落，不做 JS 渲染。

为什么需要它：RSS 给的 raw_snippet 往往只有一两句，详情页左侧要给出「根据原文实际内容」
的翻译与解析。这里用朴素但可控的做法——抓页面、去脚本样式、取 <p> 段落——拿不到就
如实说「站点拒绝抓取」，退回 RSS 摘要，不编造正文。
"""

import re
from datetime import datetime, timedelta, timezone

import httpx

from app.core.logging_config import get_logger
from app.repositories.article_enrichment_repository import (
    ContentRecord,
    get_content,
    save_content,
)

logger = get_logger(__name__)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)
_CACHE_TTL = timedelta(hours=6)
# 上限放到 2 万字：正文翻译改成「按段滚动加载」之后，需要留够整篇原文给前端分段取
_MAX_CHARS = 20000
_MIN_PARAGRAPH_CHARS = 40

_SCRIPT_STYLE = re.compile(r"<(script|style|noscript|svg)[\s\S]*?</\1>", re.IGNORECASE)
_COMMENT = re.compile(r"<!--[\s\S]*?-->")
_PARAGRAPH = re.compile(r"<p[^>]*>([\s\S]*?)</p>", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"[ \t\u00a0]+")
_BLANK_LINES = re.compile(r"\n{3,}")
_META_DESCRIPTION = re.compile(
    r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']', re.IGNORECASE
)
_OG_DESCRIPTION = re.compile(
    r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', re.IGNORECASE
)


def _clean(fragment: str) -> str:
    text = _TAG.sub(" ", fragment)
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&rsquo;", "'")
        .replace("&ldquo;", '"')
        .replace("&rdquo;", '"')
        .replace("&mdash;", "—")
    )
    return _SPACES.sub(" ", text).strip()


def extract_paragraphs(html: str) -> str:
    html = _COMMENT.sub(" ", html)
    html = _SCRIPT_STYLE.sub(" ", html)
    paragraphs = [_clean(item) for item in _PARAGRAPH.findall(html)]
    paragraphs = [item for item in paragraphs if len(item) >= _MIN_PARAGRAPH_CHARS]
    if not paragraphs:
        # 有些站点正文不在 <p> 里，退一步用 meta description 做兜底（内容少但真实）
        meta = _META_DESCRIPTION.search(html) or _OG_DESCRIPTION.search(html)
        if meta:
            return _clean(meta.group(1))[:1000]
        return ""
    text = "\n\n".join(paragraphs)
    return _BLANK_LINES.sub("\n\n", text)[:_MAX_CHARS]


def fetch_content(article_id: str, url: str, *, force: bool = False) -> ContentRecord:
    """抓正文并缓存 6 小时；失败也缓存，避免每次打开都去撞同一堵墙。"""
    cached = get_content(article_id)
    if cached and not force:
        try:
            fetched_at = datetime.fromisoformat(cached.fetched_at)
            if datetime.now(timezone.utc) - fetched_at < _CACHE_TTL:
                return cached
        except ValueError:
            pass

    record = ContentRecord(article_id=article_id, fetched_at=datetime.now(timezone.utc).isoformat())
    try:
        with httpx.Client(
            timeout=10.0,
            follow_redirects=True,
            headers={"User-Agent": _BROWSER_UA, "Accept-Language": "en,zh-CN;q=0.8"},
        ) as client:
            response = client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "html" not in content_type and "xml" not in content_type:
                record.note = f"该链接不是网页正文（{content_type or '未知类型'}），无法抽取文本"
            else:
                text = extract_paragraphs(response.text)
                if text:
                    record.ok = True
                    record.text = text
                    record.note = f"已抓取 {len(text)} 字符正文（只取可见段落，不含脚本与导航）"
                else:
                    record.note = "页面能打开但没有可识别的正文段落（可能由 JS 渲染）"
    except httpx.HTTPStatusError as error:
        record.note = f"站点返回 HTTP {error.response.status_code}，正文抓取失败"
    except Exception as error:  # noqa: BLE001 - 抓不到正文不该影响详情页
        logger.info("content fetch failed for %s: %s", url, error)
        record.note = f"正文抓取失败（{type(error).__name__}），已退回 RSS 摘要"

    save_content(record)
    return record
