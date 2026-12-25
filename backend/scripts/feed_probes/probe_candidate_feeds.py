"""临时探针：实测候选 RSS 可达性与最新条目时间，结果用于决定是否纳入 source_catalog。

用法：.\.venv\Scripts\python.exe scripts\feed_probes\probe_candidate_feeds.py（在 backend/ 目录下执行）
"""

import time
from datetime import datetime, timezone

import feedparser
import httpx

CANDIDATES = [
    ("The Register AI", "https://www.theregister.com/software/ai/headlines.atom"),
    ("TechCrunch 主站", "https://techcrunch.com/feed/"),
    ("smol.ai 新闻", "https://news.smol.ai/rss.xml"),
    ("Import AI", "https://importai.substack.com/feed"),
    ("The Decoder", "https://the-decoder.com/feed/"),
    ("Synced", "https://syncedreview.com/feed/"),
    ("MarkTechPost", "https://www.marktechpost.com/feed/"),
    ("One Useful Thing", "https://www.oneusefulthing.org/feed"),
    ("Sebastian Raschka", "https://magazine.sebastianraschka.com/feed"),
    ("20VC 投资人访谈", "https://feeds.megaphone.fm/20vc"),
    ("Acquired", "https://www.acquired.fm/rss"),
    ("Microsoft Source AI", "https://news.microsoft.com/source/topics/ai/feed/"),
    ("NVIDIA 官方", "https://www.nvidia.com/en-us/about-nvidia/rss/"),
    ("AI 科技评论", "https://www.leiphone.com/feed"),
    ("虎嗅", "https://www.huxiu.com/rss/0.xml"),
    ("新智元", "https://www.aiera.cn/feed"),
    ("机器之心英文", "https://www.jiqizhixin.com/rss"),
    ("Google News RSS", "https://news.google.com/rss/search?q=OpenAI&hl=en-US&gl=US&ceid=US:en"),
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
now = datetime.now(timezone.utc)

for name, url in CANDIDATES:
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=9.0, follow_redirects=True, headers={"User-Agent": UA}) as client:
            response = client.get(url)
        elapsed = int((time.perf_counter() - started) * 1000)
        if response.status_code != 200:
            print(f"{name:22} HTTP {response.status_code}  {elapsed}ms")
            continue
        parsed = feedparser.parse(response.content)
        entries = parsed.entries
        newest_age = "-"
        if entries:
            stamp = entries[0].get("published_parsed") or entries[0].get("updated_parsed")
            if stamp:
                newest_age = f"{round((now - datetime(*stamp[:6], tzinfo=timezone.utc)).total_seconds() / 3600, 1)}h"
        print(f"{name:22} OK   entries={len(entries):3}  newest={newest_age:8}  {elapsed}ms")
    except Exception as error:  # noqa: BLE001
        print(f"{name:22} FAIL {type(error).__name__}: {str(error)[:60]}")
