"""README 阶段：拿原文 markdown + 抽出章节大纲，交给前端用 react-markdown 渲染。

三个设计点：
- README 走 raw.githubusercontent.com，不消耗 api.github.com 的 60 次/小时配额，
  所以这一块通常比元信息更快、更可靠；
- 顺带抽出 `# 标题` 大纲（纯规则、零成本），前端拿它做「跳到哪一节」的小导航，
  长 README 不用一路滚到底才知道有哪些章节；
- `path` 参数让同一仓库里的其它 markdown（如 `README.zh-CN.md`）也能取：
  README 顶部的「中英文切换」属于仓库内部链接，站内原地切换比踢去 GitHub 更像一个产品。
  每个 path 用独立的缓存键（`readme::<path>`），互不覆盖。
"""

import re
from datetime import datetime, timedelta, timezone

from app.core.logging_config import get_logger
from app.repositories.github_repo_cache_repository import (
    CACHE_KIND_README,
    clear_repo_cache,
    load_repo_cache,
    save_repo_cache,
)
from app.tools.github_repo_api_tool import fetch_markdown_file, fetch_readme_markdown

logger = get_logger(__name__)

README_TTL = timedelta(hours=6)
# 缓存结构版本：大纲过滤规则调整后旧缓存要被判失效，否则用户还要等 6 小时才看到新目录
README_CACHE_VERSION = 2
# 超过这个长度就截断：前端渲染上百万字符会明显掉帧，而真正有用的部分通常在前面
README_MAX_CHARS = 120_000

_HEADING_PATTERN = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$", re.MULTILINE)
_FENCE_PATTERN = re.compile(r"```[\s\S]*?```")
# 标题里常见 `[名字](链接)`、`**加粗**`、`` `代码` ``：目录只保留可读文字
_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_MD_MARKS = re.compile(r"(\*\*|__|\*|_|`)")


def extract_outline(markdown_text: str, limit: int = 14) -> list[dict]:
    """抽 h1~h3 做目录；先剔掉代码块，避免把注释里的 `# xxx` 当成标题。"""
    stripped = _FENCE_PATTERN.sub("", markdown_text)
    outline: list[dict] = []
    for match in _HEADING_PATTERN.finditer(stripped):
        title = _MD_LINK.sub(r"\1", match.group(2))
        title = _MD_MARKS.sub("", title).strip()
        if not title:
            continue
        outline.append({"level": len(match.group(1)), "title": title[:80]})
        if len(outline) >= limit:
            break
    return outline


def _cache_kind(path: str) -> str:
    """主 README 沿用旧键（历史缓存还能用），其它文档按路径分桶。"""
    return CACHE_KIND_README if not path else f"{CACHE_KIND_README}::{path}"


def build_repo_readme(owner: str, repo: str, refresh: bool = False, path: str = "") -> dict:
    full_name = f"{owner}/{repo}"
    doc_path = (path or "").strip().lstrip("/")
    kind = _cache_kind(doc_path)

    if refresh:
        clear_repo_cache(full_name, kind)
    else:
        cached = load_repo_cache(full_name, kind)
        if cached is not None:
            payload, fetched_at = cached
            if (
                payload.get("cache_version") == README_CACHE_VERSION
                and fetched_at > datetime.now(timezone.utc) - README_TTL
            ):
                return payload

    try:
        if doc_path:
            text, filename, raw_url = fetch_markdown_file(owner, repo, doc_path)
        else:
            text, filename, raw_url = fetch_readme_markdown(owner, repo)
    except FileNotFoundError as error:
        payload = {
            "available": False,
            "path": doc_path,
            "filename": doc_path,
            "raw_url": "",
            "text": "",
            "char_count": 0,
            "truncated": False,
            "outline": [],
            "note": f"{error}。可以点右上角「在 GitHub 打开」直接看仓库首页与文档站。",
        }
        payload["cache_version"] = README_CACHE_VERSION
        save_repo_cache(full_name, kind, payload)
        return payload
    except Exception as error:  # noqa: BLE001 - README 失败不该让整页报错
        logger.info("readme stage failed %s (%s): %s", full_name, doc_path or "<main>", error)
        payload = {
            "available": False,
            "path": doc_path,
            "filename": doc_path,
            "raw_url": "",
            "text": "",
            "char_count": 0,
            "truncated": False,
            "outline": [],
            "note": f"README 这次没抓到（{str(error)[:140]}）。稍后点「重试这一块」即可，不影响其他模块。",
        }
        payload["cache_version"] = README_CACHE_VERSION
        save_repo_cache(full_name, kind, payload)
        return payload

    truncated = len(text) > README_MAX_CHARS
    payload = {
        "available": True,
        "path": doc_path,
        "filename": filename,
        "raw_url": raw_url,
        "text": text[:README_MAX_CHARS],
        "char_count": len(text),
        "truncated": truncated,
        "outline": extract_outline(text),
        "note": (
            f"{filename} 共 {len(text):,} 字符，这里只渲染前 {README_MAX_CHARS:,} 字符，完整版请点「原文 README」。"
            if truncated
            else ""
        ),
    }
    payload["cache_version"] = README_CACHE_VERSION
    save_repo_cache(full_name, kind, payload)
    return payload
