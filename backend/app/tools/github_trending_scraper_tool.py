"""GitHub Trending 页面解析器：拿到「today / this week」官方口径的涨星数据。

页面结构变化时只需改这一处正则；失败由上层自动降级到 GitHub Search API。
"""

import re
import time

from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.domain.enums.trending_period import TrendingPeriod
from app.domain.models.daily_digest import SourceStatus
from app.domain.models.github_repository import GithubRepository
from app.domain.registry.source_catalog import GITHUB_TRENDING_BASE_URL
from app.tools.http_client_tool import describe_network_error, get_with_egress_fallback
from app.tools.rss_feed_reader_tool import strip_html

logger = get_logger(__name__)

_ARTICLE_PATTERN = re.compile(r'<article class="Box-row"[\s\S]*?</article>')
_REPO_LINK_PATTERN = re.compile(r'<h2[^>]*>[\s\S]*?href="/([^/"]+)/([^/"]+)"')
_DESCRIPTION_PATTERN = re.compile(r'<p class="col-9[^"]*"[^>]*>([\s\S]*?)</p>')
_LANGUAGE_PATTERN = re.compile(r'itemprop="programmingLanguage">([^<]+)<')
_STARS_LINK_PATTERN = re.compile(r'href="/[^"]+/stargazers"[\s\S]*?</a>')
_FORKS_LINK_PATTERN = re.compile(r'href="/[^"]+/forks"[\s\S]*?</a>')
_GAINED_PATTERN = re.compile(r'([\d,]+)\s+stars\s+(?:today|this week)', re.IGNORECASE)
_TEXT_NUMBER_PATTERN = re.compile(r'[\d,]{1,12}')


def _to_int(raw: str) -> int:
    digits = re.sub(r"[^\d]", "", raw or "")
    return int(digits) if digits else 0


def _extract_count(block: str, link_pattern: re.Pattern[str]) -> int:
    """star / fork 数字被 <span>、<svg> 层层包住，先去掉标签再从纯文本里取最后一个数字。"""
    match = link_pattern.search(block)
    if not match:
        return 0
    numbers = _TEXT_NUMBER_PATTERN.findall(strip_html(match.group(0)))
    return _to_int(numbers[-1]) if numbers else 0


def fetch_trending(
    period: TrendingPeriod = TrendingPeriod.DAILY,
    language: str = "",
    max_items: int = 25,
) -> tuple[list[GithubRepository], SourceStatus]:
    settings = get_settings()
    since = "daily" if period == TrendingPeriod.DAILY else "weekly"
    url = f"{GITHUB_TRENDING_BASE_URL}?since={since}"
    if language:
        url += f"&language={language}"
    started = time.perf_counter()

    try:
        response = get_with_egress_fallback(url)
        html_text = response.text
    except Exception as error:  # noqa: BLE001
        reason = describe_network_error(url, error)
        logger.warning("github trending failed (%s): %s", since, reason)
        return [], SourceStatus(
            source_name=f"GitHub Trending ({since})",
            source_kind="github",
            status="failed",
            latency_ms=int((time.perf_counter() - started) * 1000),
            message=reason[:200],
        )

    blocks = _ARTICLE_PATTERN.findall(html_text)
    repositories: list[GithubRepository] = []
    for rank, block in enumerate(blocks[:max_items], start=1):
        link_match = _REPO_LINK_PATTERN.search(block)
        if not link_match:
            continue
        owner, repo_name = link_match.group(1), link_match.group(2)
        description_match = _DESCRIPTION_PATTERN.search(block)
        language_match = _LANGUAGE_PATTERN.search(block)
        gained_match = _GAINED_PATTERN.search(block)
        repositories.append(
            GithubRepository(
                full_name=f"{owner}/{repo_name}",
                owner=owner,
                repo_name=repo_name,
                description=strip_html(description_match.group(1)) if description_match else "",
                html_url=f"https://github.com/{owner}/{repo_name}",
                language=language_match.group(1).strip() if language_match else None,
                stars=_extract_count(block, _STARS_LINK_PATTERN),
                forks=_extract_count(block, _FORKS_LINK_PATTERN),
                stars_gained=_to_int(gained_match.group(1)) if gained_match else 0,
                growth_source="trending_page",
                period=period,
                rank=rank,
            )
        )

    return repositories, SourceStatus(
        source_name=f"GitHub Trending ({since}{'/' + language if language else ''})",
        source_kind="github",
        status="ok" if repositories else "empty",
        item_count=len(repositories),
        latency_ms=int((time.perf_counter() - started) * 1000),
        message="" if repositories else "页面结构可能已变化",
    )
