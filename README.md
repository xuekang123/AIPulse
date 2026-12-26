# AI Pulse · AI 每日进展与 GitHub 涨星榜

一个每天自动跑的「AI 情报 Agent」：抓取海内外 AI 前沿动态（OpenAI / Anthropic / Google DeepMind / Meta 等大厂的官方发布，加上创始人、员工、投资人的访谈与长文），再汇总 GitHub 每日涨星最多、每周星级排行前列的项目，最后用可视化看板呈现。

- 前端：React 18 + Vite 6 + TypeScript + Recharts
- 后端：Python + FastAPI + LangGraph（状态图编排）+ SQLite
- 形态：单仓前后端分离，生产模式由 FastAPI 直接托管前端构建产物，一条命令起一个端口
- 版本：v0.11.1（2026-12-26，修复被反爬站点正文抓不到：识别人机验证页并回落到该站 RSS 全文，正文标明真实来源；虎嗅这类站点从「空白译文区」变为完整正文 + 逐段翻译）
- v0.11：日报前五条改由模型比较后排序并逐条写「为什么值得关注」，首页新增「近一个月最热」板块：资讯热度 Top6（同事件自动合并）+ 开源最猛 Top5；正文译文可放大阅读；README 同仓库链接改为模块内切换
- 上一版：v0.10（GitHub 仓库有独立详情页：README 用 Markdown 渲染、AI 解读「做了什么 / 用了什么技术 / 影响谁」、热门 Issue 中文注解，四块分阶段加载；不再复用资讯详情页）

![每日简报](docs/screenshots/dashboard-desktop.png)

---

## 1. 它每天回答什么问题

| 问题 | 看板位置 | 数据来源 |
| --- | --- | --- |
| 今天哪几条最值得看、为什么？ | 每日简报 → 今日最值得关注（5 条 + 每条理由） | 模型在当天素材里比较后排序（`takeaway_rank_mode=llm`）；没有模型时按重要度排序并如实标注「规则排序」 |
| 大厂官方口径说了什么？ | AI 动态 → 官方一手 | OpenAI RSS、Google DeepMind RSS、Meta Engineering、Microsoft Research、Hugging Face、AWS ML、Google Research、Anthropic `/news` 页面解析 |
| 有没有一手访谈、内部人视角？ | AI 动态 → 人物访谈 | Latent Space、Lex Fridman、No Priors、Interconnects、Simon Willison，配合 HN 人物检索 |
| GitHub 今天什么涨得最猛？ | GitHub 热榜 → 今日涨星榜 | github.com/trending + star 快照差值 + Search API |
| 这周哪个项目最火？ | GitHub 热榜 → 本周涨星榜 | 同上，周口径 |
| 这个项目到底做了什么、用了什么技术、社区在抱怨什么？ | 点仓库 → 独立仓库详情页 | README 原文（`raw.githubusercontent.com`）+ GitHub 元信息 API + Issue 列表 + 模型解读 |
| 今天的数据可信吗？摘要是不是真 AI 摘要？ | 数据源状态 | 每个通道的抓取结果、耗时、失败原因；LLM provider 真实探测结果；四组口径说明 |

---

## 2. 架构

```mermaid
flowchart LR
  subgraph 数据源
    A1[官方博客 / 研究 feed]
    A2[科技媒体 RSS]
    A3[访谈播客 RSS]
    A4[Hacker News Algolia 检索]
    A5[GitHub Trending / Search API]
  end

  subgraph LangGraph 日报流水线
    S([START]) --> N1[fetch_official_news]
    N1 --> N2[fetch_media_news]
    N2 --> N3[fetch_interview_news]
    N3 --> N4[fetch_community_news]
    N4 --> N5[classify_news]
    N5 --> N6[fetch_github_leaderboards]
    N6 --> C{有内容吗}
    C -- 有 --> N7[compose_daily_digest]
    C -- 全空 --> N8[load_cached_news]
    N7 --> E([END])
    N8 --> E
  end

  subgraph 存储
    DB[(SQLite<br/>news_articles<br/>github_star_snapshots<br/>github_leaderboard_snapshots<br/>daily_digests)]
  end

  A1 --> N1
  A2 --> N2
  A3 --> N3
  A4 --> N4
  A5 --> N6
  N5 --> DB
  N6 --> DB
  N7 --> DB
  DB --> API[FastAPI /api/*]
  API --> FE[React 看板]
```

五个采集节点各自独立失败、互不阻断，统一进入分类打分与摘要环节，再落库、拼装日报。全部通道都空时不会产出空日报，而是回退到上一份快照并标记 `is_stale_snapshot`。

**三个时间窗（口径写进日报正文，不是隐藏参数）**：

| 渠道 | 窗口 | 配置项 | 为什么是这个值 |
| --- | --- | --- | --- |
| 新闻媒体 | 24 小时 | `AI_PULSE_NEWS_LOOKBACK_HOURS=24` | 「每日最新」的本义 |
| 官方博客 | 72 小时 | `AI_PULSE_OFFICIAL_LOOKBACK_HOURS=72` | 大厂官方博客本就低频，实测 OpenAI feed 最新一篇也可能已 59h 前，48h 会稳定为 0 |
| 访谈 / 一手声音 | 168 小时（7 天） | `AI_PULSE_INTERVIEW_LOOKBACK_HOURS=168` | 深度访谈不是每天都有，24h 窗口下必然为空 |

---

## 3. 目录结构（路径即职责）

```
ai-pulse/
├─ start-dev.ps1                       # 一键启动：装依赖 → 起后端 → 起前端
├─ backend/
│  ├─ requirements.txt
│  ├─ pytest.ini                       # pytest 配置（tests 目录、pythonpath）
│  ├─ .env.example                     # 所有配置项说明，前缀 AI_PULSE_
│  ├─ tests/
│  │  ├─ conftest.py                    # TestClient fixture + 建库，直接打 app 不起真端口
│  │  ├─ test_api_contract.py           # 接口契约：健康检查/HEAD/JSON 404/分页/口径一致/榜单
│  │  ├─ test_classifier_rules.py       # 规则：摘录清洗/无模型不写摘要/相关性闸门/访谈判定
│  │  ├─ test_news_detail.py            # 详情页契约：字段齐、无模型时解读必须标 rule、不联网
│  │  ├─ test_article_identity.py       # 站内链接不 404：旧 id/URL 都能回到当前那条
│  │  ├─ test_digest_narrative.py       # 日报要点标题先过翻译链路、失败退原文
│  │  ├─ test_content_chunk_service.py  # 正文切段不丢字/短段落合并/滚动翻译缓存与失效
│  │  ├─ test_news_detail_stages.py     # 文章详情五阶段：各自可调、首屏不碰网络、未知 id 404
│  │  ├─ test_google_news_link.py       # Google News 中转链接解析回原文站
│  │  ├─ test_egress_proxy.py           # 出口选择优先级：显式代理 → 系统代理 → 直连
│  │  ├─ test_frame_policy_probe.py     # 站点是否允许 iframe：响应头判定与缓存
│  │  ├─ test_github_repo_detail.py     # 仓库详情四阶段：配额/无 README/限流/无模型 全部降级不报错
│  │  └─ test_settings_llm.py           # 模型配置：只回掩码、清除密钥、字段回落
│  └─ app/
│     ├─ main.py                        # create_app() 工厂 + SPA 静态托管 + HEAD 路由 + JSON 404
│     ├─ core/                          # settings.py 配置、logging_config.py 日志
│     ├─ domain/
│     │  ├─ enums/                      # 公司 / 分类 / 渠道类型 / 榜单周期 枚举
│     │  ├─ models/                     # 新闻、仓库、日报、榜单快照 领域模型
│     │  └─ registry/                   # 公司目录、分类目录（含关键词与颜色）、数据源目录、
│     │                                 # repo_tech_catalog 技术名词典（识别 README 里的技术栈）
│     ├─ repositories/                  # SQLite 建表与各表读写；article_enrichment_repository 管正文/译文/分块译文/解读缓存，
│     │                                 # github_repo_cache_repository 管仓库页四块的分级缓存
│     ├─ tools/                         # 单个外部能力：RSS 读取、Anthropic 页面解析、HN 检索、GitHub Trending 解析、
│     │                                 # GitHub Search、github_repo_api_tool（README raw 通道 / 仓库元信息 / Issue）、LLM 调用
│     ├─ services/
│     │  ├─ news/                       # 多通道抓取聚合、分类打分、摘要生成、公司档案派生、详情组装与 id 解析
│     │  ├─ github/                     # 榜单抓取 + star 快照增量 + 当日榜单冻结；
│     │  │                              # github_repo_lookup_service（在最新日报双榜里定位仓库）；
│     │  │                              # stages/ 下四块独立阶段：repo_overview / repo_readme / repo_issues / repo_insight
│     │  ├─ digest/                     # 日报拼装、叙述生成、刷新任务管理（单飞）
│     │  ├─ content/                    # 正文抽取（段落清洗，最多 20000 字符）
│     │  ├─ translation/                # 长文翻译、语言判定、正文分块与按需续翻（content_chunk_service）
│     │  ├─ insights/                   # 站内解读：模型七段深度解读 + 无模型时的规则速览
│     │  ├─ media/                      # 音视频识别与可嵌入判定
│     │  └─ settings/                   # 模型配置读写（DPAPI 加密，只回掩码）
│     ├─ agents/
│     │  ├─ state/                      # LangGraph 全局状态定义
│     │  ├─ graph/                      # 状态图装配（五采集节点 + 条件分支）
│     │  └─ nodes/                      # 每个节点一个文件，文件名即动作
│     ├─ api/
│     │  ├─ routers/                    # health / catalog / news / github / digest
│     │  ├─ schemas/                    # 对外响应模型
│     │  └─ mappers/                    # 领域模型 → 响应模型
│     └─ workers/daily_digest_scheduler.py  # asyncio 定时刷新
└─ frontend/
   └─ src/
      ├─ api/                          # httpClient + 每个后端资源一个文件
      ├─ hooks/                        # useAsyncResource 打底；useNewsFeed 负责分页，useDailyDigest 负责轮询，
      │                                # useArticleStages / useRepoDetailStages 负责详情页的分阶段并发
      ├─ context/CatalogContext.tsx    # 公司/分类/渠道目录，全局只拉一次
      ├─ components/
      │  ├─ layout/                    # 侧栏导航、顶栏
      │  ├─ common/                    # 指标卡、徽章、状态点、空态、错误态、骨架屏、下拉菜单、
      │  │                             # MarkdownView（react-markdown + GFM + HTML 白名单 + 相对地址补齐）
      │  ├─ digest/                    # 头条卡、指标组、LangGraph 轨迹时间线、渠道健康
      │  ├─ news/                      # 新闻卡（双轨摘要）、紧凑行、列表、筛选栏
      │  ├─ github/                    # 周期切换、榜单表格、涨星图、语言分布；
      │  │  └─ detail/                 # 仓库详情页五张卡：概览 / AI 解读（折叠）/ 技术栈 / README / 热门 Issue
      │  ├─ detail/                    # 站内资讯详情页：AI 解读大板块、左解析、正文分段滚动翻译、右原站窗口
      │  ├─ settings/                  # 模型配置弹窗（密钥只走内存，不回显）
      │  └─ charts/                    # 分类环形图、公司声量条形图
      ├─ context/                      # CatalogContext 目录（只拉一次）、ThemeContext 明暗与主题色
      ├─ pages/                        # 四个主页面 + 文章详情页 + 仓库详情页，只负责组合组件
      ├─ types/                        # 与后端 schema 一一对应的 TS 类型
      ├─ lib/                          # 纯函数：格式化、标签文案
      └─ styles/globals.css            # 设计令牌 + 全部样式 + 三档响应式（1024/720/560）
```

约定：`pages` 不写业务逻辑，`components` 不直接发请求，请求统一收在 `hooks` + `api`，展示逻辑收在 `lib`。这样换 UI 框架或做移动端时，`api` / `hooks` / `types` 可以整层复用。

---

## 4. 快速开始与验证

前置：Python 3.11+、Node 18+。

```powershell
# 1) 后端依赖
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # 可选：填 LLM key / GitHub token

# 2) 前端依赖与构建
cd ..\frontend
npm install
npm run build               # 产出 dist，供后端托管

# 3) 跑测试（不起端口，直接 TestClient）
cd ..\backend
.\.venv\Scripts\python.exe -m pytest tests     # 当前 81 passed

# 4) 起服务（单端口 8000，同时提供 API 与页面）
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000/ 即是看板，接口文档在 http://127.0.0.1:8000/docs。也可以直接跑根目录的 `start-dev.ps1`（后端 8000 + 前端 5173 热更新双进程模式）。

首次启动数据库是空的，页面会显示「今日数据正在准备」。点「抓取最新」触发一次完整流水线（本机实测约 20 秒，产出 43 条新闻与 30 个仓库）。

### 配置项

全部通过环境变量或 `backend/.env` 配置，前缀 `AI_PULSE_`：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `AI_PULSE_SQLITE_PATH` | `var/ai_pulse.sqlite3` | 数据库路径 |
| `AI_PULSE_HTTP_TIMEOUT_SECONDS` | `20` | 单次抓取超时（OpenAI 的 RSS 单篇近 1MB，12s 在并发时会被挤爆） |
| `AI_PULSE_HTTP_PROXY` | 空（自动读 Windows 系统代理） | 出口代理，如 `http://127.0.0.1:10090`；**浏览器能上、后端抓不到就是这个原因**，详见 `docs/迭代-v0.7-出口代理与海外渠道.md` |
| `AI_PULSE_NEWS_LOOKBACK_HOURS` | `24` | 新闻媒体时间窗 |
| `AI_PULSE_OFFICIAL_LOOKBACK_HOURS` | `72` | 官方博客时间窗 |
| `AI_PULSE_INTERVIEW_LOOKBACK_HOURS` | `168` | 访谈 / 一手声音时间窗 |
| `AI_PULSE_HN_MIN_POINTS` | `40` | 社区通道只收热度达标的 HN 帖（且必须有外链） |
| `AI_PULSE_GOOGLE_NEWS_MODE` | `auto` | `auto\|on\|off`；auto 下探测可达才启用 |
| `AI_PULSE_GITHUB_TOKEN` | 空 | 填了 GitHub Search 限额从 10 次/分升到 30 次/分 |
| `AI_PULSE_SCHEDULER_ENABLED` | `true` | 是否开定时刷新 |
| `AI_PULSE_DIGEST_REFRESH_INTERVAL_MINUTES` | `180` | 定时刷新间隔 |
| `AI_PULSE_LLM_PROVIDER` | `auto` | `auto\|openai\|ollama\|none`，auto = 有 key 走 OpenAI 兼容，无 key 探测本机 Ollama |
| `AI_PULSE_LLM_API_KEY` | 空 | 空且无 Ollama 时摘要降级为「原文摘录」，绝不伪造 AI 摘要 |
| `AI_PULSE_LLM_BASE_URL` / `AI_PULSE_LLM_MODEL` | OpenAI / `gpt-4o-mini` | 兼容任何 OpenAI 协议的模型服务 |
| `AI_PULSE_LLM_SUMMARY_MAX_ARTICLES` | `30` | 单次日报最多调用模型多少条，控成本 |
| `AI_PULSE_LLM_SETTINGS_PATH` | `var/llm_settings.json` | 页面「模型配置」的落盘位置；测试可指向临时目录 |

### 在页面上配模型（不用改 .env）

右上角「⚙ 模型配置」可以填 provider / Base URL / 模型名 / API Key，点「测试连接」先验证，再「保存并生效」——**不需要重启**，下一次抓取就用新模型写摘要。

密钥怎么被保护（界面里也原样写着）：

- 只由后端接收并落盘到 `backend/var/llm_settings.json`（已进 `.gitignore`），页面不写 localStorage / cookie；
- Windows 下用 **DPAPI（当前用户作用域）加密**，换系统账户或换机器都解不开，实测落盘文件内**不含明文**；
- DPAPI 不可用时降级为明文 + 文件权限 `0600`，并在接口 `key_protection` 字段里如实标注「本地文件（权限 0600）」，不会假装已加密；
- 读取接口只回掩码（`sk-…abcd`），响应结构里根本没有放原文的字段；
- 清空并保存会真的删掉已存密钥，回落到 `.env` 里那一份（如果有）。

---

## 5. 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET / HEAD | `/api/health` | 服务、数据库文件名、LLM provider 与探测说明、Google News 探测、三个时间窗 |
| GET | `/api/catalog` | 公司、分类、渠道三类元数据（前端筛选与图表共用） |
| GET | `/api/news` | 新闻列表：公司/分类/渠道/关键词筛选 + `limit(≤200)` / `offset` 显式翻页；不传 `lookback_hours` 时按渠道窗口过滤，且以**最新日报的生成时间**为窗口锚点（条数与日报严格一致，不会因为过了几十分钟就少一条）；响应带 `total / limit / offset / has_more` |
| GET | `/api/news/defaults` | 列表页默认口径：`default_lookback_hours: 0`（跟随日报口径）、三个渠道窗口、默认页大小 |
| GET | `/api/news/{id}` | 单条详情 |
| GET | `/api/news/{id}/overview` | 详情页第 1 阶段（毫秒级、不出网）：标题、机构、分类、来源、时间、摘要、媒体类型；媒体判定用本地规则 `detect_media_offline()`，未知站点返回 `can_embed=null` |
| GET | `/api/news/{id}/source?refresh=true` | 详情页第 2 阶段：解析发布方真实地址（Google News 中转链接换回原文站），带 `is_aggregator_link` / `resolve_failed` 与内嵌能力 |
| GET | `/api/news/{id}/translation?refresh=true` | 详情页第 3 阶段：标题与摘要中译（`source=llm\|machine\|none`） |
| GET | `/api/news/{id}/content?refresh=true` | 详情页第 4 阶段：正文抓取（`source=page\|rss`）、分块 `chunk_count/chunk_size/chunks`、首屏已译段落 |
| GET | `/api/news/{id}/insight?refresh=true` | 详情页第 5 阶段：站内解读（`mode=llm\|rule`），依赖正文与中文摘要，故前端最后请求 |
| GET | `/api/news/{id}/detail?refresh=true` | 聚合视图：内部复用上面五个阶段（同一套实现），供整体刷新、调试与命令行调用 |
| POST | `/api/news/{id}/content-translations` | 正文按段续翻：body `{indices:[...]}`（一次 ≤4 段），已缓存的直接回、未缓存的现翻并落库，返回 `{chunk_size, chunk_count, items:[{chunk_index,text_zh,source,model}]}`；详情页滚动到底时自动调用 |
| POST | `/api/news/translations` | 列表页批量补译：body `{ids:[...]}`，每轮最多新翻 8 条（4 线程），返回已就绪译文与 `pending`（剩余待翻条数），前端据此多轮增量补全 |
| GET | `/api/github/repositories/{owner}/{repo}/overview` | **仓库详情第 1 阶段（毫秒级）**：榜单事实（今日/本周涨星、名次、抓取时间）+ 可选 GitHub 元信息（Issue 数、License、创建时间、头像、话题）。配额用尽时退回榜单字段，`profile_source=leaderboard` 并在 `profile_note` 写明怎么补 |
| GET | `/api/github/repositories/{owner}/{repo}/readme?refresh=true&path=README.zh.md` | 第 2 阶段：README 原文（走 `raw.githubusercontent.com`，**不消耗 API 配额**）+ 章节大纲（h1~h3，已剥 Markdown 链接语法）+ 字符数/截断说明；`path` 用于在同仓库内切到其它 Markdown 文档（禁绝对路径与 `..`，只放行 `.md/.markdown/.mdx/.rst/.txt`） |
| GET | `/api/github/repositories/{owner}/{repo}/issues?refresh=true` | 第 3 阶段：按评论数排序的 open Issue（已排除 PR），返回 `state=ok\|empty\|quota\|failed`；`quota` 带恢复时间与配 token 的办法 |
| GET | `/api/github/repositories/{owner}/{repo}/insight?refresh=true` | 第 4 阶段：AI 项目解读（一句话定位、做了什么、解决什么、技术栈、架构、影响范围、适合谁、上手步骤、风险、成熟度、热门 Issue 注解），`mode=llm\|rule`，`rule` 时 `note` 明说「不是 AI 解读」 |
| GET | `/api/github/repositories/{owner}/{repo}` | 兼容端点：仓库基础信息（榜单定位 + 元信息），保留给命令行与旧前端 |
| GET | `/api/github/leaderboard?period=daily\|weekly&refresh=true` | 榜单，含总星、周期涨星、日均、真实 `captured_at`；默认复用当日冻结快照 |
| GET | `/api/digest/latest` | 最新日报：头条、要点、`takeaway_reasons`（每条为什么值得关注）、`takeaway_rank_mode`（`llm` 模型排序 / `rule` 规则排序）、指标、渠道健康、LangGraph 轨迹、`summary_mode`、三个窗口 |
| GET | `/api/highlights/monthly?days=30` | 首页「近一个月最热」：资讯热度 Top6（按重要度，同一事件自动合并）+ 开源最猛 Top5（优先窗口内 Star 增量，快照不足时退回「日榜上榜次数」并在 `repo_note` 说明）+ 机构 / 话题声量 Top5 |
| GET | `/api/digest/dates` | 可用日报日期列表（前端历史切换用） |
| GET | `/api/digest/{date}` | 指定日期日报 |
| POST | `/api/digest/refresh?force_github=true` | 手动触发一次抓取（单飞，正在跑时返回进行中） |
| GET | `/api/digest/refresh-status` | 刷新进度与 `last_error`，前端据此轮询 |
| GET | `/api/settings/llm` | 当前模型配置（**只回掩码**，含 `has_api_key`、`key_protection`、`llm_ready`、`llm_note`） |
| PUT | `/api/settings/llm` | 保存配置并立即生效；`api_key` 传新值、`clear_api_key=true` 删已存密钥；只改单项时其余自动回落已有值 |
| POST | `/api/settings/llm/test` | 用当前表单参数试连一次（OpenAI 兼容 / Ollama），返回 `latency_ms` 与样例回包；401/403/404/429 给中文归因 |

未匹配的 `/api/*` 返回 JSON 404（`{"detail": "接口不存在：/api/xxx"}`），不会掉进 SPA 的 index.html。

---

## 6. 分类、摘要与排序口径

**新闻分类（9 类）**：模型发布、产品与功能、研究与论文、资本与商业、政策与安全、人事与访谈、算力与基础、开源生态、行业观察。

判定顺序：

1. **访谈双条件**：渠道是访谈类 **且** 标题语义也指向人物/对话，才归「人事与访谈」——只靠渠道会把任何播客内容都打成访谈；
2. 标题命中关键词权重 ×2、摘要命中 ×1，取最高分；
3. 全为 0 落「行业观察」（兜底）。

词表刻意不用公司名/产品名（`claude`、`gemini`、`llama`、`gpt-`）和泛词（`agent`、`app`、`用户`、`产品`）：早期版本因此把「产品与功能」撑到 14/28 条，现在实测降到 4 条。

**AI 相关性闸门**：综合科技媒体的 RSS 混杂大量非 AI 内容，只有「标题命中 AI 关键词」或「摘要命中 2 个以上不同 AI 关键词」才保留。社区通道另有质量闸门：HN 帖必须带外链（丢弃 `news.ycombinator.com/item` 自帖）、过滤 `Show HN` / `Ask HN` / 情绪帖。

**摘要双轨（关键）**：`summary_mode` 明确区分两种状态，前端也用不同徽章区分，不存在「把原文截断冒充摘要」：

| `summary_mode` | 条件 | `ai_summary` | 前端 |
| --- | --- | --- | --- |
| `llm` | 有 OpenAI 兼容 key 或本机 Ollama | 模型生成的中文摘要 | 「AI 摘要」徽章 |
| `excerpt` | 两者都没有 | 空字符串 | 「原文摘录」徽章 + 弱化的原文摘要 |

摘录清洗会剥 HTML 标签/实体与「点击查看原文 / Read more / The post … appeared first on …」这类样板，剩余不足 12 字一律留空（避免「TechCrunch」这种站点名残渣单独成句）。

**GitHub 涨星**：Trending 页面解析 + star 快照差值 + Search API；主榜口径为「今日涨星」，副口径「本周涨星」。每次榜单会写 `github_leaderboard_snapshots` 冻结当日结果，`captured_at` 是真实抓取时间而不是生成时间，避免每次打开看板都看到不同的数字。

---

## 7. 数据源与可达性（中国网络实测，2026-12）

内置 27 个 RSS 源 + 16 组 HN 检索 + GitHub 两条通道，全部按实测可达性筛选过：

- ✅ **官方一手（7）**：OpenAI 官方、Google DeepMind 官方、Google Research、Microsoft Research、Meta Engineering、Hugging Face 官方、AWS 机器学习博客
- ✅ **科技媒体（15）**：TechCrunch AI、TechCrunch 主站（AI 过滤）、The Decoder、The Verge AI、Ars Technica AI、MIT Technology Review、WIRED AI、MarkTechPost、虎嗅（AI 过滤）、量子位、InfoQ 中文 AI、IT之家（AI 过滤）、爱范儿、少数派、Solidot
- ✅ **访谈与一手声音（5）**：Latent Space、Lex Fridman Podcast、No Priors、Interconnects、Simon Willison
- ✅ **社区（HN Algolia）**：12 家公司检索 + 4 个话题检索（融资、芯片算力、开源模型发布、监管诉讼）+ 人物访谈检索
- ❌ **实测不可达（已不放入默认清单）**：Import AI（超时）、20VC megaphone（404）、Acquired（404）、Microsoft Source AI（403）、NVIDIA 官方（0 条）、AI 科技评论（502）、新智元（超时）、Google News RSS（超时）、a16z / Bessemer / Lightspeed / Khosla（404）、极客公园（403）、雷峰网（502）、TechNode（403）、钛媒体（超时）、VentureBeat（429）、Engadget（202）、Cohere / Stability / 品玩（0 条）、机器之心（0 条）、36氪（0 条）

不可达清单记录在 `services/news/company_watch_service.py` 的 `UNREACHABLE_OFFICIAL_FEEDS` 里，附实测时间，避免后人反复重试同一批失效地址。任一通道失败都不影响整体，失败原因会显示在「数据源状态」页。

---

## 8. 页面

| 每日简报（深色） | 每日简报（浅色） |
| --- | --- |
| ![每日简报](docs/screenshots/dashboard-desktop.png) | ![每日简报 浅色](docs/screenshots/dashboard-light.png) |

首页「近一个月最热」与「今日最值得关注（AI 排序 + 理由）」（v0.11，1440×2400 整页）：

![首页月度板块](docs/screenshots/digest-monthly-1440.png)

| AI 动态 | GitHub 热榜 |
| --- | --- |
| ![AI 动态](docs/screenshots/news-desktop.png) | ![GitHub 热榜](docs/screenshots/github-desktop.png) |

站内详情页（AI 解读可折叠 / 左下本站译文 / 右下原站窗口，两栏各自滚动）与仓库详情：

| 文章详情·解读折叠（深色，默认） | 文章详情·展开完整解读 |
| --- | --- |
| ![文章详情 折叠](docs/screenshots/article-detail-collapsed-dark-1440.png) | ![文章详情 展开](docs/screenshots/article-detail-expanded-dark-1440.png) |

| 文章详情（浅色） | 窄屏单列（760px） |
| --- | --- |
| ![文章详情 浅色](docs/screenshots/article-detail-collapsed-light-1440.png) | ![窄屏详情](docs/screenshots/article-detail-narrow-760.png) |

仓库详情（v0.10，独立页面，不再复用资讯详情页）：首屏 1440×900 与整页 1440×1600。

| 仓库详情·首屏 |
| --- |
| ![仓库详情](docs/screenshots/repo-detail-1440.png) |

![仓库详情整页](docs/screenshots/repo-detail-tall-1440.png)

数据源状态与模型配置弹窗：

| 数据源状态 | 模型配置（含密钥保护说明） |
| --- | --- |
| ![数据源状态](docs/screenshots/sources-desktop.png) | ![模型配置](docs/screenshots/settings-modal-light-1440.png) |

**主题**：右上角三档明暗（深色 / 浅色 / 跟随系统）+ 四颗主题色圆点（紫罗兰 / 海蓝 / 翡翠 / 玫红），两两自由组合共 8 套外观。也可用 URL 直接锁定：`?theme=light&accent=emerald`（便于分享与嵌入）。

**宽屏**：内容区上限 1600px 并水平居中，顶栏与内容同宽对齐，1920px 下不再出现右侧大片空白（见 `docs/screenshots/dashboard-wide-1920.png`）。

**筛选栏**：公司 / 分类 / 渠道各自独占一行，每行都有自己的「全部」，行内横向排列不换行（公司按海外一线 / 国内大厂 / 其他机构分组，每组一行，超出横向滚动）。

**站内详情页（v0.6）**：全站所有新闻与仓库链接都不再直跳外站，统一进 `/article/:id` 与 `/github/:owner/:repo`。页面自上而下三块：

1. **AI 解读（整页宽，本页核心，默认折叠）**：默认只露一段摘要，底部渐隐 + 「展开完整解读 ⌄」；点开后与下方分栏共享高度，解读自身内部滚动，不会把译文挤没。模型模式输出七段——行文概述、背景、关键点（4~7 条）、为什么重要、影响面、后续观察（2~4 条）、关键实体；右上角「用模型重新解读」强制重算。没有可用模型时明确写「规则速览」并说明原因，不冒称 AI。
2. **左下：本站译文**：中文标题 / 摘要 / 正文。正文按 900 字切段，首屏先译前 2 段；之后**在这个卡片内部滚动**续翻——顺着读在已译末端补下一批，直接拖到底则补末尾那几段（每批 ≤4 段，逐段落库），未译段显示占位 + 英文原文。
3. **右上：原站窗口**：YouTube/B 站/Spotify 直接嵌播放器，与左栏等高、内部滚动；禁止 iframe 的站点**不再留一整屏空白**，而是收缩成一张说明卡（原因 + 「在新标签页打开原文」+ 原始链接），并保留「再试一次内嵌」。

窄屏（≤1024）自动改为上下堆叠 + 整页滚动，详见 `docs/迭代-v0.6-模块内滚动与折叠解读.md`。

**GitHub 仓库详情页（v0.10）**：仓库链接不再进资讯详情页，改走 `/github/:owner/:repo`，四块各自请求、各自出骨架：

1. **概览卡**：头像、语言、License、今日/本周涨星与名次（来自日报冻结的双榜）、总星/Fork/Open Issue/最近推送/创建时间，外加「榜单口径」一行说明数据是哪天的；GitHub 元信息取不到时退回榜单字段并写明原因。
2. **AI 项目解读**（折叠 190px + 渐隐 + 展开）：一句话定位、它做了什么、解决了什么问题、架构、影响范围、适合谁、上手步骤、风险、成熟度徽标。技术栈只列语言/框架/库/运行时/数据库/基础设施，README 的特性名与规则条数不算技术栈。
3. **README 卡片内滚动**：`react-markdown` + GFM + HTML 白名单渲染（徽章、`<picture>`、`<details>` 都能正常显示），相对图片/链接自动补成 `raw.githubusercontent.com` 与 `github.com/.../blob/HEAD`；顶部横滑章节 chips 一键跳到对应标题；README 取自 raw 通道，**不占 GitHub API 配额**。
4. **热门 Issue**：按评论数排序的 8 条 open Issue（排除 PR），先给「AI 看社区关注点」中文注解，再列原始条目；被限流时显示 `state=quota` 与恢复时间，而不是空白或报错。

页面结构同资讯详情页：外壳锁一屏，左右两栏各自滚；≤1200px 回落单列。

**滚动模型**：外壳锁定一屏（`100dvh`），页面本身永不滚动，滚动只发生在内容区（`.page`）；详情页再细到左右两栏各自滚。这样内容再多，页头、侧栏与解读也不会被滚走。

**翻译标注**：卡片与详情页都会标出译文来源——`模型翻译` / `机器翻译` / `未翻译`。列表页首屏先渲染英文原文，随后按 8 条一轮增量补译并就地替换，不会卡在加载态。

**日报要点溯源与「为什么重要」（v0.11）**：头条卡下方的「今日最值得关注」是日报层结论：模型模式由模型在当天素材里比较后排序（标题旁标「AI 排序 + 理由」），每条下面写一句「为什么重要」（影响谁、改变了什么、为什么比别的更值得看）；没有模型时按重要度排序并如实标「规则排序」，理由只写可核对的事实（分数、今日名次、来源类型、距今时间），不编推断。同一事件的重复报道只保留一条（标题词 + 中文摘要双指纹去重）。规则模式下每条都带「出处 →」跳到对应站内详情页；模型归纳的要点如果没有可对应条目，会标「模型归纳，无单条来源」，不硬造链接。

**首页「近一个月最热」（v0.11）**：紧接今日结论，独立请求、独立出骨架，失败也不影响日报主体。左栏资讯热度 Top6（近 30 天按重要度，同事件合并），右栏开源最猛 Top5（优先窗口内 Star 增量；快照不足两天时退回「日榜上榜天数」并在卡片里写明口径），底部给出本月机构声量与话题分布。所有名次都能点进站内详情页 / 仓库详情页。

**站内链接一定能点开**：条目 id 与数据库真实行做了双向对齐（`UpsertResult.id_by_url` + `resolve_article`），历史日报快照里的旧 id 也能按 URL 回到当前那条，不会出现「点出处 → 却 404」。

响应式三档：>1024 左侧栏 + 双列、720–1024 顶部横向导航 + 指标两列、<720 单列卡片流 + 排行榜转卡片、≤560 导航四等分。窄屏实拍见 `docs/screenshots/dashboard-tablet-860.png` 与 `docs/screenshots/news-mobile-390.png`。

> 截图说明：Chrome 无头模式窗口最小约 500 CSS 宽，`--force-device-scale-factor=2` 只放大位图不改变 CSS 宽度，因此本仓库窄屏截图是 500 CSS 宽的实拍；390px 下的布局由 CSS 保证（560 断点用 `grid-template-columns: repeat(4, minmax(0,1fr))`，四个导航项总宽恒等于容器宽度，不会裁切）。

---

## 9. 已知边界

- 抓取依赖公开 RSS 与页面结构，站点改版会导致单通道失效；失败只降级不报错，看板会明确标出哪个通道挂了。
- **未配置 LLM key 且本机无 Ollama 时，`ai_summary` 为空**，界面显示「原文摘录」。这是刻意的诚实降级：规则无法生成中文摘要，宁可留空也不把原文截断当摘要。配上 key 或装 Ollama 后自动切换，无需改代码。
- **后端默认不读系统代理**：浏览器能打开 Hugging Face / Google News，是因为系统代理（Internet 选项）只对浏览器生效；Python 进程直连会 ConnectTimeout，界面就显示「抓取失败 / Google News 未启用」。v0.7 起后端按「`AI_PULSE_HTTP_PROXY` → Windows 系统代理 → 直连」的优先级选出口，并在网络层失败时换另一条出口重试一次；代理开关 60 秒内自动生效，不需要重启。**代理没开时，被墙的域名仍然会失败**——这是网络事实，不是程序 bug。
- 中国网络下 Google / xAI / Mistral / NVIDIA 的官方口径基本抓不到（`blog.google`、`x.ai`、`mistral.ai` 均超时），覆盖以可公开访问的 RSS 为界；v0.7 接上出口代理后，Google News 与 Hugging Face 已能抓到，其余站点取决于代理线路质量。
- Google News 是聚合器：条目里显示的媒体名取自 RSS 的 `<source>`（如 The New York Times / Reuters），质量参差不齐，个别小站（Yahoo Finance、Motley Fool 之类）也会混进来；要更干净的源，优先看「官方一手」与「访谈」两个通道。
- GitHub「今日涨星」来自 Trending 页面口径，与 GitHub 官方 API 的 star 事件流不完全等价；周榜为快照差值，冷启动首日没有历史快照时会退回 Trending 周口径。
- 开源生态（`open_source`）分类当前常态是 0 条：开源发布类消息多走 GitHub / X，公开 RSS 里很难稳定命中，属数据源限制而非规则缺陷。
- 目前只做只读聚合，不做推送；定时刷新默认 3 小时一次。
- 界面保存的 API Key 落在本机 `backend/var/llm_settings.json`。DPAPI 只能保证「换账户 / 换机器解不开」，无法防住**已经拿到你当前 Windows 账户权限**的人；多人共用一台机器时请改用 `.env` + 系统级密钥管理，或干脆用本机 Ollama 离线跑。
- 浅色主题与四套主题色覆盖到全部页面与弹窗，但第三方图表库的调色板（分类环形图、公司声量图）仍是固定的分类色，只随数据变化、不随主题家族变化。
- **右侧内嵌窗口会被不少站点拒绝**：OpenAI、TechCrunch、GitHub 等通过 `X-Frame-Options` / CSP 禁止 iframe，浏览器不报错只给白屏。已知禁止的站点直接渲染收缩版说明卡（原因 + 新标签页打开 + 原始链接）；其余站点在详情接口里先读一次响应头（`services/media/frame_policy_probe.py`，按 host 缓存 6 小时），声明禁止的同样直接给说明卡，探测失败的退回「先试内嵌、9 秒超时降级」；有些站点不报错也不超时、只渲染空白，页头留了「显示空白？」手动切换入口。左侧解析内容不受影响。
- **音视频没有逐字稿与对话翻译**：YouTube 页面在当前网络 SSL 不可达、其字幕还需要凭据，B 站/Spotify 同样需要字幕或授权，所以详情页只内嵌播放器 + 中文节目简介，并明确写「转写不可用及原因」，不编造对话内容。要做真逐字稿需要可用的出口代理或第三方字幕 API。
- 正文抽取只取 `≥40 字` 的可见段落，最多保留 20000 字符（够一整篇长访谈）；页面按 900 字切段、滚动续翻，不再只翻前 1500 字。付费墙、纯 JS 渲染的站点仍可能只拿到 meta 描述，此时页面会标明正文来源是 RSS 摘要。
- **有些站点直接给脚本返回人机验证页**（虎嗅实测：HTTP 200、16KB、`<p>` 只有 1 个，正文是阿里云 WAF 滑块；无头 Chrome 渲染同样被拦）。v0.11.1 起先识别这类挑战页（阿里云 WAF / Cloudflare / 滑动验证），再回该站 RSS 的 `<description>` 找同一条目取全文（虎嗅 feed 里带整篇 HTML），正文标成 `source=feed`，卡片上挂「正文来自该站 RSS 全文」，note 写明拦截原因；RSS 只给摘要的站点仍然如实留空，不拿验证页文案或标题凑正文。**不尝试绕过滑块/验证码。**
- 滚动翻译按需出网：每批最多 4 段，同一段译过就落库（按 `text_hash` 校验），原文改动后旧译文自动失效重翻；网络或模型失败时该段显示「尚未翻译」+ 原文，不阻塞其余段落。
- 滚动容器是「模块」不是「窗口」：外壳锁定一屏，`.page` 是唯一的外层滚动区，详情页的译文卡与原站窗口各自滚。用脚本直接改窗口 `scrollY` 不会触发续翻，需要滚动对应容器（`[data-scroll-root]`）。
- 展开完整解读时，解读与下方分栏按比例共享高度（分栏保底 42% / 220px），两边都是内部滚动——即「展开」不等于「整页往下铺」，深读靠各自窗口滚。
- **GitHub API 未配 token 时只有 60 次/小时**：仓库页的 Issue 数与最近推送、热门 Issue、榜单补全都走 `api.github.com`，正常浏览十几页就会打满。打满后页面不报错：概览退回榜单字段（`profile_source=leaderboard`）、Issue 卡显示 `quota` 态与恢复时间。配 `AI_PULSE_GITHUB_TOKEN` 后提到 5000 次/小时。README 走 `raw.githubusercontent.com`，不占这个配额。
- **仓库详情只在最新日报的双榜范围内可查**：掉出榜单的老仓库访问 `/github/:owner/:repo` 会 404，并提示「可能已掉出榜单」，不做全站任意仓库查询（那会绕过榜单口径，也更容易被 API 限流）。
- **月度开源榜的分母取决于快照**：Star 增量需要同一仓库在窗口内至少两次快照，冷启动当天算不出来，此时页面退回「日榜上榜天数」口径并在 `repo_note` 里说明，不会拿 0 涨星充数。
- 本仓库的窄屏截图是 500 CSS 宽实拍（Chrome 无头窗口下限）；320–390px 的布局由 CSS 保证，未逐机型实拍。

扩展方式（加公司、加分类、加渠道、换摘要模型、改移动端）见 [docs/extension-guide.md](docs/extension-guide.md)。本轮按验收清单的逐条整改结论见 [docs/验收整改报告-v0.2.md](docs/验收整改报告-v0.2.md)，v0.3 主题与配置见 [docs/迭代-v0.3-主题与配置.md](docs/迭代-v0.3-主题与配置.md)，v0.4 详情页与翻译见 [docs/迭代-v0.4-详情页与翻译.md](docs/迭代-v0.4-详情页与翻译.md)，v0.5 解读与滚动翻译见 [docs/迭代-v0.5-解读与滚动翻译.md](docs/迭代-v0.5-解读与滚动翻译.md)，v0.6 模块内滚动与折叠解读见 [docs/迭代-v0.6-模块内滚动与折叠解读.md](docs/迭代-v0.6-模块内滚动与折叠解读.md)，v0.7 出口代理与海外渠道见 [docs/迭代-v0.7-出口代理与海外渠道.md](docs/迭代-v0.7-出口代理与海外渠道.md)，v0.8 中转链接解析与正文抽取见 [docs/迭代-v0.8-中转链接解析与正文抽取.md](docs/迭代-v0.8-中转链接解析与正文抽取.md)，v0.9 分模块加载见 [docs/迭代-v0.9-分模块加载.md](docs/迭代-v0.9-分模块加载.md)，v0.10 仓库详情页见 [docs/迭代-v0.10-仓库详情页.md](docs/迭代-v0.10-仓库详情页.md)，v0.11 前五条理由与月度板块见 [docs/迭代-v0.11-前五条理由与月度板块.md](docs/迭代-v0.11-前五条理由与月度板块.md)。
