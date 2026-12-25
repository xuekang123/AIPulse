"""GitHub 仓库详情的数据通道：仓库元信息、README 原文、热门 Issue。

三个通道刻意走不同出口，原因写在每段注释里：
- README 走 `raw.githubusercontent.com`：它**不消耗 API 配额**，未配置 token 时
  `api.github.com` 每小时只有 60 次，详情页一次要拉两三个接口，很容易用完；
- 元信息与 Issue 只能走 `api.github.com`（raw 没有这些字段），因此配额用尽时必须
  如实抛 `GithubQuotaExceeded` 让上层降级，而不是伪造数据；
- 所有请求都经过 `get_with_egress_fallback`，沿用项目统一的代理出口策略。
"""

import time
from datetime import datetime, timezone

import httpx

from app.core.logging_config import get_logger
from app.tools.http_client_tool import get_with_egress_fallback

logger = get_logger(__name__)

GITHUB_API_ROOT = "https://api.github.com"
GITHUB_RAW_ROOT = "https://raw.githubusercontent.com"

# README 的常见文件名：GitHub 允许 README/readme/README.rst 等多种写法，
# 逐个试比先查 tree 更省一次 API 调用
README_FILENAMES = (
    "README.md",
    "readme.md",
    "README.markdown",
    "Readme.md",
    "README.rst",
    "README",
)


class GithubQuotaExceeded(RuntimeError):
    """GitHub API 限流：未配 token 每小时 60 次，用完后必须等窗口重置。"""

    def __init__(self, reset_at: str, message: str = "") -> None:
        self.reset_at = reset_at
        super().__init__(
            message
            or f"GitHub API 配额已用完（未配置 AI_PULSE_GITHUB_TOKEN 时每小时 60 次），{reset_at} 后自动恢复"
        )


def _reset_text(response: httpx.Response) -> str:
    raw = response.headers.get("x-ratelimit-reset")
    if not raw:
        return "约一小时后"
    try:
        moment = datetime.fromtimestamp(int(raw), tz=timezone.utc).astimezone()
    except (TypeError, ValueError):
        return "约一小时后"
    return moment.strftime("%H:%M")


def _api_get(path: str, params: dict | None = None) -> dict | list:
    """访问 api.github.com，把限流与 404 翻成上层能识别的异常。"""
    url = f"{GITHUB_API_ROOT}{path}"
    started = time.perf_counter()
    try:
        response = get_with_egress_fallback(url, params=params, with_github_auth=True)
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        body = (error.response.text or "").lower()
        if status == 403 and "rate limit" in body:
            raise GithubQuotaExceeded(_reset_text(error.response)) from error
        if status == 404:
            raise FileNotFoundError(f"GitHub 上没有这个资源：{path}") from error
        raise RuntimeError(f"GitHub 返回 HTTP {status}（{path}）") from error
    logger.info("github api %s -> %d in %dms", path, response.status_code, (time.perf_counter() - started) * 1000)
    return response.json()


def _pick(payload: dict, key: str, default=None):
    value = payload.get(key)
    return default if value is None else value


def fetch_repository_profile(owner: str, repo: str) -> dict:
    """仓库元信息：星标、Fork、Issue 总数、License、创建/最近推送时间、主页等。"""
    payload = _api_get(f"/repos/{owner}/{repo}")
    if not isinstance(payload, dict):
        raise RuntimeError("GitHub 返回的仓库信息格式不对")
    license_info = payload.get("license") or {}
    return {
        "full_name": _pick(payload, "full_name", f"{owner}/{repo}"),
        "description": _pick(payload, "description", "") or "",
        "html_url": _pick(payload, "html_url", f"https://github.com/{owner}/{repo}"),
        "homepage": _pick(payload, "homepage", "") or "",
        "language": _pick(payload, "language"),
        "stars": int(_pick(payload, "stargazers_count", 0)),
        "forks": int(_pick(payload, "forks_count", 0)),
        "watchers": int(_pick(payload, "subscribers_count", 0)),
        "open_issues": int(_pick(payload, "open_issues_count", 0)),
        "license": license_info.get("spdx_id") or license_info.get("name") or "",
        "topics": list(_pick(payload, "topics", []) or [])[:12],
        "created_at": _pick(payload, "created_at", ""),
        "pushed_at": _pick(payload, "pushed_at", ""),
        "default_branch": _pick(payload, "default_branch", "main"),
        "archived": bool(_pick(payload, "archived", False)),
        "size_kb": int(_pick(payload, "size", 0)),
        "owner_avatar": ((payload.get("owner") or {}).get("avatar_url")) or "",
    }


def fetch_readme_markdown(owner: str, repo: str) -> tuple[str, str, str]:
    """取 README 原文：返回 (markdown 文本, 文件名, 原始地址)。

    走 raw 域名而不是 API 的 `/readme`（后者会把 markdown 包成 base64 JSON，还吃配额）。
    `HEAD` 这个 ref 在 raw 上可用，等价于默认分支，不用先查 default_branch。
    """
    last_error: Exception | None = None
    for filename in README_FILENAMES:
        url = f"{GITHUB_RAW_ROOT}/{owner}/{repo}/HEAD/{filename}"
        try:
            response = get_with_egress_fallback(url)
        except httpx.HTTPStatusError as error:
            # 404 = 这个文件名不存在，继续试下一个；其他状态码才算真失败
            if error.response.status_code == 404:
                continue
            last_error = error
            continue
        except Exception as error:  # noqa: BLE001 - 网络异常不阻断其他文件名尝试
            last_error = error
            continue
        if not response.text.strip():
            last_error = RuntimeError(f"{filename} 是空文件")
            continue
        return response.text, filename, url
    if last_error is not None:
        logger.warning("readme fetch failed for %s/%s: %s", owner, repo, last_error)
        raise RuntimeError(f"README 抓取失败：{str(last_error)[:160]}")
    raise FileNotFoundError("仓库根目录没有 README（试过 README.md / readme.md / README.rst 等命名）")


def fetch_markdown_file(owner: str, repo: str, path: str) -> tuple[str, str, str]:
    """取仓库里任意一个文件（站内 README 互相跳转时用）：返回 (文本, 文件路径, 原始地址)。

    为什么需要它：中文 README 顶部常有 `[English](README.md)`、`[中文](README.zh-CN.md)`，
    这类链接属于同一仓库的内部文档。让它们跳到 github.com 新窗口，等于把读者从站内详情页踢出去；
    走 raw 通道把目标文件取回来，就能在当前卡片里原地切换，而且不消耗 API 配额。

    `path` 直接来自前端（用户点的是 README 里的链接），所以必须自己挡掉路径穿越与非 markdown 文件。
    """
    cleaned = (path or "").strip().lstrip("/")
    if not cleaned or ".." in cleaned or len(cleaned) > 400:
        raise FileNotFoundError(f"不支持的文档路径：{path}")
    if not cleaned.lower().endswith((".md", ".markdown", ".mdx", ".rst", ".txt")):
        raise FileNotFoundError(f"只支持在站内打开 markdown 文档，{cleaned} 请到 GitHub 查看")

    url = f"{GITHUB_RAW_ROOT}/{owner}/{repo}/HEAD/{cleaned}"
    try:
        response = get_with_egress_fallback(url)
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 404:
            raise FileNotFoundError(f"仓库里没有这个文件：{cleaned}") from error
        raise RuntimeError(f"文档抓取失败（HTTP {error.response.status_code}）：{cleaned}") from error
    if not response.text.strip():
        raise FileNotFoundError(f"{cleaned} 是空文件")
    return response.text, cleaned, url


def fetch_hot_issues(owner: str, repo: str, limit: int = 8) -> list[dict]:
    """热门 Issue：按评论数倒序取 open 状态，排除 PR（Issues 接口会把 PR 混进来）。"""
    payload = _api_get(
        f"/repos/{owner}/{repo}/issues",
        params={"state": "open", "sort": "comments", "direction": "desc", "per_page": max(limit * 2, 12)},
    )
    if not isinstance(payload, list):
        raise RuntimeError("GitHub 返回的 Issue 列表格式不对")

    issues: list[dict] = []
    for item in payload:
        if item.get("pull_request"):
            continue
        labels = [str((label or {}).get("name", "")).strip() for label in item.get("labels") or []]
        reactions = item.get("reactions") or {}
        issues.append(
            {
                "number": int(item.get("number") or 0),
                "title": (item.get("title") or "").strip(),
                "url": item.get("html_url") or "",
                "comments": int(item.get("comments") or 0),
                "reactions": int(reactions.get("total_count") or 0),
                "labels": [label for label in labels if label][:6],
                "created_at": item.get("created_at") or "",
                "updated_at": item.get("updated_at") or "",
                "author": ((item.get("user") or {}).get("login")) or "",
                # 只留开头，够模型判断「在聊什么」，又不至于把整段日志塞进提示词
                "body_excerpt": (item.get("body") or "").strip()[:600],
            }
        )
        if len(issues) >= limit:
            break
    return issues
