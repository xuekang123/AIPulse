"""原文正文抽取：只抓 HTML 里的可见段落，不做 JS 渲染。

为什么需要它：RSS 给的 raw_snippet 往往只有一两句，详情页左侧要给出「根据原文实际内容」
的翻译与解析。这里用朴素但可控的做法——抓页面、去脚本样式、取 <p> 段落——拿不到就
如实说「站点拒绝抓取」，退回 RSS 摘要，不编造正文。

v0.11.1：不少中文站点（虎嗅、36 氪等）对脚本直接返回阿里云 WAF 滑块验证页，
页面里 0 个正文段落。这种情况先识别出来（不再笼统说「可能由 JS 渲染」），
再退到该站 RSS 的 <description> 全文去取真实段落（见 feed_body_fallback_service）。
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
from app.services.content.feed_body_fallback_service import find_feed_body
from app.tools.google_news_link_tool import is_google_news_link, resolve_google_news_link
from app.tools.http_client_tool import get_with_egress_fallback

logger = get_logger(__name__)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)
_CACHE_TTL = timedelta(hours=6)
# 上限放到 2 万字：正文翻译改成「按段滚动加载」之后，需要留够整篇原文给前端分段取
_MAX_CHARS = 20000
_MIN_PARAGRAPH_CHARS = 40
# Google News 中转页的样板文案：命中就说明没解析出真实地址，不能当正文
_GOOGLE_BOILERPLATE_MARKERS = ("Comprehensive up-to-date news coverage", "aggregated from sources all over the world")


def _is_google_news_boilerplate(text: str) -> bool:
    return len(text) < 400 and any(marker in text for marker in _GOOGLE_BOILERPLATE_MARKERS)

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
# 正文容器：先找 <article>，再退到 <main>。整页找 <p> 会把左侧一整排导航菜单也算成段落
_ARTICLE_BLOCK = re.compile(r"<article[\s>][\s\S]*?</article>", re.IGNORECASE)
_MAIN_BLOCK = re.compile(r"<main[\s>][\s\S]*?</main>", re.IGNORECASE)
# 容器内也要先摘掉导航区，站点常把菜单塞进 <article> 里的 <header>/<nav>
_CHROME_BLOCK = re.compile(
    r"<(nav|header|footer|aside|form)[\s>][\s\S]*?</\1>", re.IGNORECASE
)
# 菜单串的特征：整段没有一个句末标点，却有一堆空格分隔的词
_SENTENCE_END = re.compile(r"[.!?。！？]")
_JUNK_MARKERS = ("Skip to navigation", "Skip to main content", "Sign in", "Accept all cookies")
# 正文最短可信长度：低于这个值说明容器没抓对，退回整页策略
_MIN_ARTICLE_CHARS = 400

# 人机验证 / 反爬挑战页的特征：命中就说明「页面能打开但不是文章」
_CHALLENGE_MARKERS = (
    "aliyun_waf",
    "滑动验证页面",
    "aliyun-slide",
    "cf-challenge",
    "cf_chl_opt",
    "Just a moment...",
    "Attention Required! | Cloudflare",
    "Openresty Firewall",
    "SecCheck",
)


def _is_challenge_page(html: str) -> bool:
    """判断拿到的是一张「人机验证 / 反爬挑战」页，而不是文章页。"""
    head = html[:8000]
    return any(marker in head for marker in _CHALLENGE_MARKERS)


def _is_menu_blob(text: str) -> bool:
    """判断「一整段其实是一排菜单链接」：没有句末标点且单词密度极高。"""
    if any(marker in text for marker in _JUNK_MARKERS):
        return True
    if len(text) < 120:
        return False
    return not _SENTENCE_END.search(text)


def _paragraphs_from(html: str) -> str:
    paragraphs = [_clean(item) for item in _PARAGRAPH.findall(html)]
    paragraphs = [item for item in paragraphs if len(item) >= _MIN_PARAGRAPH_CHARS and not _is_menu_blob(item)]
    return "\n\n".join(paragraphs)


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

    # 1) 优先在正文容器里取：<article> 优先，其次 <main>，都太短才退回整页
    for pattern in (_ARTICLE_BLOCK, _MAIN_BLOCK):
        blocks = sorted(pattern.findall(html), key=len, reverse=True)
        for block in blocks:
            scope = _CHROME_BLOCK.sub(" ", block)
            text = _paragraphs_from(scope)
            if len(text) >= _MIN_ARTICLE_CHARS:
                return _BLANK_LINES.sub("\n\n", text)[:_MAX_CHARS]

    # 2) 整页兜底：先摘掉导航/页眉页脚再取段落
    text = _paragraphs_from(_CHROME_BLOCK.sub(" ", html))
    if not text:
        # 有些站点正文不在 <p> 里，退一步用 meta description 做兜底（内容少但真实）
        meta = _META_DESCRIPTION.search(html) or _OG_DESCRIPTION.search(html)
        if meta:
            return _clean(meta.group(1))[:1000]
        return ""
    return _BLANK_LINES.sub("\n\n", text)[:_MAX_CHARS]


def fetch_content(
    article_id: str,
    url: str,
    *,
    source_name: str = "",
    force: bool = False,
) -> ContentRecord:
    """抓正文并缓存 6 小时；失败也缓存，避免每次打开都去撞同一堵墙。

    `url` 可能是 Google News 的中转链接：那种页面只有一段样板文案，
    必须先换成发布方真实地址，否则正文只有 98 个字符、译文区一片空白。

    `source_name` 用于「页面被人机验证拦住」时回到该站 RSS 取全文；
    不传就只走页面抓取，行为和旧版一致。
    """
    cached = get_content(article_id)
    if cached and not force:
        try:
            fetched_at = datetime.fromisoformat(cached.fetched_at)
            if datetime.now(timezone.utc) - fetched_at < _CACHE_TTL:
                return cached
        except ValueError:
            pass

    record = ContentRecord(article_id=article_id, fetched_at=datetime.now(timezone.utc).isoformat())
    target_url = url
    if is_google_news_link(url):
        resolved = resolve_google_news_link(url)
        if resolved:
            target_url = resolved
        else:
            record.note = (
                "这条是 Google News 的中转链接，未能解析出发布方原文地址；"
                "Google 的跳转页本身没有正文，只能点右侧「打开原文」阅读"
            )
            save_content(record)
            return record

    note_reason = ""
    try:
        response = get_with_egress_fallback(
            target_url,
            timeout=15.0,
            headers={"User-Agent": _BROWSER_UA, "Accept-Language": "en,zh-CN;q=0.8"},
        )
        content_type = response.headers.get("content-type", "")
        if "html" not in content_type and "xml" not in content_type:
            note_reason = f"该链接不是网页正文（{content_type or '未知类型'}），无法抽取文本"
        elif _is_challenge_page(response.text):
            note_reason = "原站点返回人机验证页（如阿里云 WAF 滑块 / Cloudflare 挑战），纯 HTTP 抓不到正文"
        else:
            text = extract_paragraphs(response.text)
            if text and _is_google_news_boilerplate(text):
                # 兜底：解析失败但也没报错时，别把 Google 的样板文案当正文
                note_reason = "抓到的是 Google News 中转页的样板文案，不是文章正文，已丢弃"
            elif text:
                record.ok = True
                record.text = text
                record.source = "page"
                record.note = f"已抓取 {len(text)} 字符正文（只取可见段落，不含脚本与导航）"
                save_content(record)
                return record
            else:
                note_reason = "页面能打开但没有可识别的正文段落（可能由 JS 渲染）"
    except httpx.HTTPStatusError as error:
        note_reason = f"站点返回 HTTP {error.response.status_code}，正文抓取失败"
    except Exception as error:  # noqa: BLE001 - 抓不到正文不该影响详情页
        logger.info("content fetch failed for %s: %s", url, error)
        note_reason = f"正文抓取失败（{type(error).__name__}），已退回 RSS 摘要"

    # 页面这条路走不通：回到该站 RSS 的 <description> 全文再试一次（虎嗅等站点即靠这条）
    feed_text, feed_note = find_feed_body(source_name, target_url) if source_name else ("", "")
    if feed_text:
        record.ok = True
        record.text = feed_text
        record.source = "feed"
        record.note = f"{note_reason}；{feed_note}"
    else:
        record.note = f"{note_reason}；{feed_note}" if feed_note else note_reason

    save_content(record)
    return record
