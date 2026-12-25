"""临时探针（第二轮）：重点验证「投资人 / 股东视角」与国内 AI 媒体的可达性。"""

import time
from datetime import datetime, timezone

import feedparser
import httpx

CANDIDATES = [
    ("a16z", "https://a16z.com/feed/"),
    ("Sequoia", "https://www.sequoiacap.com/feed/"),
    ("Bessemer", "https://www.bvp.com/atlas/rss.xml"),
    ("20VC libsyn", "https://thetwentyminutevc.libsyn.com/rss"),
    ("Acquired megaphone", "https://feeds.megaphone.fm/acquired"),
    ("Y Combinator", "https://www.ycombinator.com/blog/rss"),
    ("Lightspeed", "https://lsvp.com/feed/"),
    ("Khosla", "https://www.khoslaventures.com/feed"),
    ("极客公园", "https://www.geekpark.net/rss"),
    ("InfoQ 中文", "https://www.infoq.cn/feed/ai"),
    ("No Priors 复查", "https://feeds.megaphone.fm/nopriors"),
    ("机器之心 复查", "https://www.jiqizhixin.com/rss"),
    ("量子位 复查", "https://www.qbitai.com/feed"),
    ("IT之家 复查", "https://www.ithome.com/rss/"),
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
            print(f"{name:20} HTTP {response.status_code}  {elapsed}ms")
            continue
        parsed = feedparser.parse(response.content)
        entries = parsed.entries
        newest_age = "-"
        if entries:
            stamp = entries[0].get("published_parsed") or entries[0].get("updated_parsed")
            if stamp:
                newest_age = f"{round((now - datetime(*stamp[:6], tzinfo=timezone.utc)).total_seconds() / 3600, 1)}h"
        print(f"{name:20} OK   entries={len(entries):3}  newest={newest_age:8}  {elapsed}ms")
    except Exception as error:  # noqa: BLE001
        print(f"{name:20} FAIL {type(error).__name__}: {str(error)[:60]}")
