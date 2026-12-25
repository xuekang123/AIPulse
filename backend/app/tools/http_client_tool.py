"""统一 HTTP 客户端：集中处理超时、UA、GitHub Token，避免每个抓取器各写一套。"""

from contextlib import contextmanager
from typing import Iterator

import httpx

from app.core.settings import get_settings


@contextmanager
def create_http_client(with_github_auth: bool = False) -> Iterator[httpx.Client]:
    settings = get_settings()
    headers = {
        "User-Agent": settings.http_user_agent,
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
    }
    if with_github_auth:
        headers["Accept"] = "application/vnd.github+json"
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"
    client = httpx.Client(
        timeout=settings.http_timeout_seconds,
        headers=headers,
        follow_redirects=True,
    )
    try:
        yield client
    finally:
        client.close()
