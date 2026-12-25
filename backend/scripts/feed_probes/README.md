# RSS 探针脚本

这三个脚本是「决定某个源能不能放进 `app/domain/registry/source_catalog.py`」时用的实测工具，**不参与线上运行**，也不被 `app/` 里任何代码 import。

作用：在不改动线上目录的前提下，批量打一批候选 RSS，输出「是否连通、返回条目数、最新条目距今多少小时」，据此决定纳入 / 降级 / 排除。`source_catalog.py` 里的屏蔽清单（以及 `services/news/company_watch_service.py` 的 `UNREACHABLE_OFFICIAL_FEEDS`）就是这么来的。

| 文件 | 探测范围 |
| --- | --- |
| `probe_candidate_feeds.py` | 第一批：主流科技媒体与国内 AI 媒体的可达性 |
| `probe_investor_feeds.py` | 第二批：投资人 / 股东视角（a16z、Sequoia、Bessemer、Lightspeed、Khosla、20VC、Acquired 等） |
| `probe_extra_feeds.py` | 第三批：补充候选（AWS / Google Research / 爱范儿 / 少数派 / Azure / Databricks 等） |

用法（务必在 `backend/` 目录下、用项目 venv，脚本只依赖 `httpx` 与 `feedparser`）：

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\feed_probes\probe_extra_feeds.py
```

输出是纯文本表格，直接看「条目数 / 最新条目距今小时 / 错误」，然后把结论写回 `source_catalog.py`，并在 `company_watch_service.py` 的不可达清单里留一行实测记录。
