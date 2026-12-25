"""临时探针：验证一批候选 RSS 在本机网络下的可达性与新鲜度。

用法：.\.venv\Scripts\python.exe scripts\feed_probes\probe_extra_feeds.py
结果只用于调整 source_catalog，不参与线上运行。
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx

CANDIDATES: list[tuple[str, str]] = [
    ("AWS 机器学习博客", "https://aws.amazon.com/blogs/machine-learning/feed/"),
    ("Azure 博客", "https://azure.microsoft.com/en-us/blog/feed/"),
    ("微软 365 开发博客", "https://devblogs.microsoft.com/feed/"),
    ("Google Research", "https://research.google/blog/rss/"),
    ("Cohere", "https://cohere.com/blog/rss.xml"),
    ("Stability AI", "https://stability.ai/news?format=rss"),
    ("Databricks", "https://www.databricks.com/feed"),
    ("雷峰网", "https://www.leiphone.com/feed"),
    ("爱范儿", "https://www.ifanr.com/feed"),
    ("品玩", "https://www.pingwest.com/feed"),
    ("少数派", "https://sspai.com/feed"),
    ("TechNode 中文", "https://cn.technode.com/feed/"),
    ("钛媒体", "https://www.tmtpost.com/rss.xml"),
    ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("Engadget AI", "https://www.engadget.com/rss.xml"),
]


def probe(name: str, url: str) -> str:
    try:
        response = httpx.get(
            url,
            timeout=8.0,
            follow_redirects=True,
            headers={"User-Agent": "AIPulseAgent/0.2 (+https://github.com/trending)"},
        )
    except Exception as error:  # noqa: BLE001 - 探针只需要原因字符串
        return f"FAIL  {name:22s} {type(error).__name__}: {error}"
    if response.status_code != 200:
        return f"FAIL  {name:22s} HTTP {response.status_code}"
    body = response.text
    count = body.count("<item") + body.count("<entry")
    newest = ""
    for token in ("<pubDate>", "<published>", "<updated>"):
        start = body.find(token)
        if start != -1:
            newest = body[start + len(token) : body.find("<", start + len(token))][:40]
            break
    age = ""
    try:
        from email.utils import parsedate_to_datetime

        parsed = parsedate_to_datetime(newest)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age = f"{(datetime.now(timezone.utc) - parsed).total_seconds() / 3600:.1f}h ago"
    except Exception:  # noqa: BLE001
        age = newest or "?"
    return f"OK    {name:22s} items={count:4d} newest={age}"


def main() -> None:
    with ThreadPoolExecutor(max_workers=8) as pool:
        for line in pool.map(lambda pair: probe(*pair), CANDIDATES):
            print(line)


if __name__ == "__main__":
    main()
