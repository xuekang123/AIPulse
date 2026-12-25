# 扩展指南

这份文档说明怎么在不动主干逻辑的前提下扩展 AI Pulse：加一家公司、加一个分类、加一条数据源、换一份摘要模型，以及将来改造成移动端时哪些层能直接复用。

总原则：**元数据放 `domain/registry/`，能力放 `tools/`，编排放 `services/` 与 `agents/`，对外契约放 `api/schemas/`。** 新增内容的成本应该是一条记录，而不是一次改造。

---

## 1. 新增一家追踪公司

以新增「Mistral AI」为例，改三处，全部是声明式的。

**① 加枚举**（`backend/app/domain/enums/ai_company.py`）

```python
class AiCompany(StrEnum):
    ...
    MISTRAL = "mistral"
```

**② 加档案**（`backend/app/domain/registry/ai_company_catalog.py`）

```python
CompanyProfile(
    key=AiCompany.MISTRAL,
    display_name="Mistral AI",
    english_name="Mistral AI",
    region=REGION_OVERSEAS,
    brand_color="#fa520f",
    official_feeds=("https://mistral.ai/feed.xml",),   # 没有 RSS 就留空
    news_query='"Mistral AI"',
    aliases=("mistral", "mixtral", "arthur mensch"),
),
```

**③ 重启服务。** 之后这些会自动生效，无需改代码：

- 分类器认领这家公司（靠 `aliases` 做标题关键词匹配）
- `/api/catalog` 返回新的筛选项，前端公司筛选下拉、公司声量图自动出现
- 若填了 `official_feeds`，官方一手抓取节点会自动带上它
- 颜色取自 `brand_color`，前端 `CompanyBadge` 直接用

> 提醒：`official_feeds` 里的地址必须实测可达。抓不到只会让该通道失败并显示在「数据源状态」页，不会阻断流水线，但白占一个通道位。中国网络下 `mistral.ai`、`x.ai`、`blog.google` 目前均超时。

只想让某家公司出现在「不做单独追踪、但仍算 AI 相关」的场景，归到 `AiCompany.OTHER` 即可，不需要新增枚举。

---

## 2. 新增一个新闻分类

**① 加枚举**（`domain/enums/news_category.py`）**② 加目录**（`domain/registry/news_category_catalog.py`，含中文名、优先级、判定关键词）。

分类器按下面顺序决策，新增分类只要保证关键词不与其他分类高度重叠：

1. 渠道是访谈/播客类，且标题语义也对得上 → 强制 `PEOPLE_INTERVIEW`
2. 标题命中关键词，权重 ×2；摘要命中，权重 ×1
3. 取总分最高的分类；全为 0 时落到 `INDUSTRY_VIEW`（兜底分类）

`CategoryProfile` 的实际字段只有 `key / label / color / description / keywords`，没有「重要度权重」这种字段——分类在日报里的排序不按分类幂等打分，而是按条目自身的重要度（来源 priority、是否官方一手、是否人物访谈等）排序，因此新增分类不需要额外配权重。

`CATEGORY_PROFILES` 的顺序决定前端筛选器与图例顺序。另外要保证「模型发布」「产品与功能」这两类的关键词**不要写公司名/产品名**（`claude`、`gemini`、`llama`、`gpt-`）：一旦写进去，几乎所有条目都会被吸到这两类，实测会把产品与功能类撑到 14/28 条。同理，泛词（`agent`、`app`、`用户`、`产品`）也不能进词表。

前端无需改动：分类标签通过 `/api/catalog` 下发，`CategoryDonutChart` 与 `NewsFilterBar` 都是遍历目录渲染的。

---

## 3. 新增一条数据源

`domain/registry/source_catalog.py` 里有四组清单：`OFFICIAL_FEED_SOURCES`、`MEDIA_FEED_SOURCES`、`INTERVIEW_FEED_SOURCES`、`RESEARCH_FEED_SOURCES`，以及 `COMMUNITY_HN_QUERIES`/`COMPANY_HN_QUERIES`/`TOPIC_HN_QUERIES` 三组 Hacker News 检索词。

```python
NewsFeedSource(
    source_name="The Information · AI",
    feed_url="https://www.theinformation.com/feed",
    source_kind=SourceKind.NEWS_MEDIA,
    language="en",
    default_company=AiCompany.OTHER,
    priority=78,               # 60~95，越高重要度基线越高
    lookback_hours=72,         # 不填则用该渠道的全局窗口
),
```

字段语义：

- `source_kind`：实际枚举只有 `OFFICIAL_BLOG` / `NEWS_MEDIA` / `INTERVIEW` / `RESEARCH` / `COMMUNITY` / `SOCIAL` / `GITHUB`（没有 `TECH_MEDIA`，科技媒体就是 `NEWS_MEDIA`），决定相关性闸门的宽严与重要度加成
- `default_company`：该源默认归属公司；填 `OTHER` 时会走 AI 相关性过滤（标题命中，或摘要命中 ≥2 个不同关键词）
- `priority`：进 `source_catalog` 的排序与重要度基线
- `lookback_hours`：不给就跟随渠道窗口，即新闻 24h / 官方 72h / 访谈 168h（三个窗口都可通过 `AI_PULSE_*_LOOKBACK_HOURS` 调整）

非 RSS 的站点（例如 Anthropic 只有新闻页）走 `tools/` 里专门的解析器，参照 `anthropic_news_scraper_tool.py`：一个 `fetch_xxx()` 返回 `list[RawNewsItem]`，再由 `services/news/news_ingestion_service.py` 归并进同一批。这样分类、去重、落库、前端展示全部复用。

**加完务必实测。** 仓库里有现成的探针脚本 `backend/scripts/feed_probes/`（README 说明了三批探测范围），直接跑就能得到「能否连通 / 返回条目数 / 最新条目距今小时」。不可达的源应当直接从清单移除或降级，而不是留着每天刷失败——「数据源状态」页的每一行都会被用户看到；同时把实测结论补一行到 `company_watch_service.py` 的 `UNREACHABLE_OFFICIAL_FEEDS`，避免后人重复踩坑。

---

## 4. 换摘要模型 / 接自建模型

摘要的行为完全由「有没有可用的模型」决定，不做假：

| 情形 | `summary_mode` | `ai_summary` | 前端表现 |
| --- | --- | --- | --- |
| 有可用 provider（OpenAI 兼容 / Ollama） | `llm` | 模型生成的中文摘要 | 「AI 摘要」徽章 |
| 没有 key、也没有本地 Ollama | `excerpt` | **空字符串** | 「原文摘录」徽章 + 弱化的原文摘要，绝不把截断的原文冒充 AI 摘要 |

切 provider 靠这几个环境变量（`app/core/settings.py`，前缀 `AI_PULSE_`）：

```env
AI_PULSE_LLM_PROVIDER=auto           # auto | openai | ollama | none
AI_PULSE_LLM_BASE_URL=https://your-gateway/v1
AI_PULSE_LLM_API_KEY=sk-xxx
AI_PULSE_LLM_MODEL=your-model
AI_PULSE_LLM_SUMMARY_MAX_ARTICLES=30 # 单次日报最多调用模型多少条，控成本
```

- `auto`：有 key 走 OpenAI 兼容接口，没有 key 但本机 11434 端口有 Ollama 就走 Ollama，都没有就降级为摘录
- 调用点只有 `tools/llm_completion_tool.py` 一处（含 `resolve_llm_status()` 真实探测），`services/news/news_summary_service.py` 负责批量（8 条/批）生成条目摘要，`services/digest/digest_summary_service.py` 负责日报层的叙述
- 当前真实状态可以直接看 `GET /api/health` 的 `llm_provider` / `llm_note`，「数据源状态」页也会原样展示，不用去猜

> 日报层的语言结论（中文/英文各占几成）用的是众数而不是首条，样本 <5 条时直接写「样本不足」，不要拿几条英文源就宣布「以英文为主」。

**界面填 key（v0.3 起）**：除了 `.env`，也可以在页面右上角「⚙ 模型配置」里填 provider / base_url / model / API Key，保存后立即生效，无需重启。界面配置落在 `backend/var/llm_settings.json`，优先级高于 `.env`；清掉界面的 key 会自动回落到 `.env` 那一份。

- 写入：`services/settings/llm_settings_service.py`（校验 + 落盘）
- 加密：`core/llm_config_store.py`，Windows 用 DPAPI（当前用户作用域）加密，`llm_settings.json` 里不出现明文；DPAPI 不可用时降级为明文 + 文件权限 0600，并在 `key_protection` 字段如实标注
- 读接口 `GET /api/settings/llm` 只返回掩码（`sk-…abcd`），**响应结构里没有放原文的字段**，前端拿不到也就无从泄露
- 新增 provider 时改三个地方：`LlmSettingsIn.provider` 的白名单（`api/schemas/settings_schemas.py`）、`tools/llm_completion_tool.py` 的 `test_connection()`、以及 `LlmSettingsModal.tsx` 里的 `PROVIDERS` 卡片数组

---

## 4.1 主题与主题色（换肤）

两套明暗 × 四套强调色，全部靠 CSS 变量，组件里不写死颜色：

| 维度 | 落点 | 说明 |
| --- | --- | --- |
| 明暗 | `<html data-theme="dark\|light">` | `styles/globals.css` 的 `:root` 是深色默认值，`[data-theme="light"]` 整块覆盖同名令牌 |
| 强调色 | `<html data-accent="violet\|ocean\|emerald\|rose">` | 只覆盖 `--accent*`、`--badge-accent-fg`、`--glow-*`，不动背景与文字 |
| 状态 | `context/ThemeContext.tsx` | localStorage（`ai-pulse.theme` / `ai-pulse.accent`）+ 系统主题监听；也支持 `?theme=light&accent=ocean` 直接锁定 |

加第五套强调色：在 `globals.css` 里补 `[data-accent="xxx"]` 与 `[data-theme="light"][data-accent="xxx"]` 两组令牌，再往 `AccentPicker.tsx` 的 `ACCENTS` 加一条即可，组件层零改动。

> 硬规则：组件里禁止出现 `#hex` / `rgba()`。新增颜色先加令牌，否则浅色主题下会出现「一半深一半浅」的脏色块（本轮就把 20 多处历史硬编码颜色清成了令牌）。

---

## 5. 新增一个页面或一块可视化

前端四层职责分离，新页面按同样的切法：

1. `src/types/xxx.ts` — 与后端 schema 对齐的类型
2. `src/api/xxxApi.ts` — 一个资源一个文件，函数只做请求与类型标注
3. `src/hooks/useXxx.ts` — 封装加载 / 错误 / 重试 / 保留旧数据（列表类参考 `useNewsFeed` 的分页写法）
4. `src/pages/XxxPage.tsx` — 只做布局组合，数据来自 hook

图表统一放 `components/charts/`，公用原子组件放 `components/common/`。样式全部写在 `styles/globals.css`，用设计令牌（`--surface`、`--accent`、`--space-*`、`--radius-*`），不要在组件里写行内颜色，否则换主题或做移动端会出现两套视觉。

指标卡这类「数字要带颜色」的组件，用语义 tone（`tone="accent|pink|good|cyan"`）而不是传 hex：深浅两套主题各有一套对比度达标的色值，传 hex 到了浅色主题就变成一片浅灰看不清。

> 踩过的坑：Recharts 默认挂载动画，在无头浏览器截图或首屏 SSR 快照里会渲染成空白。所有图表都加了 `isAnimationActive={false}`，新增图表请保持一致。

---

## 6. 改造成移动端（React Native / 小程序）

现有代码按「能不能搬走」分了三档：

| 层 | 可复用性 | 说明 |
| --- | --- | --- |
| `types/`、`lib/` | 直接复用 | 纯类型与纯函数，零 DOM 依赖 |
| `api/`、`hooks/` | 直接复用 | 只依赖 `fetch`，换成 RN 的 `fetch` 或小程序请求库即可 |
| `context/` | 几乎直接复用 | 只做目录缓存，不碰 DOM |
| `components/`、`pages/` | 需要重写视图 | 逻辑已抽到 hooks，重写只涉及 JSX 与样式 |

具体做法：

1. 把 `api/`、`hooks/`、`types/`、`lib/` 抽成一个 `packages/core`（或直接软链），Web 与移动端共用
2. 移动端按 `components` 的分组镜像出 `mobile/components/{digest,news,github}`，一一对应已有区块
3. 断点策略已在 CSS 里做了三档（1024 单列 / 720 卡片化 / 560 导航四等分），移动端可以直接沿用「单列卡片流」的信息层级，不必重新设计
4. 排行榜表格在 <720 已切成卡片行（`.leaderboard` 的 display:block 规则），这就是移动端列表的雏形

后端不需要任何改动：接口返回的是扁平 JSON，列表接口用 `limit + offset` 的显式翻页（响应里带 `total / limit / offset / has_more`），没有依赖浏览器滚动位置或游标链接这类 Web 假设；CORS 白名单通过 `AI_PULSE_CORS_ALLOW_ORIGINS` 加域名即可。

> 窄屏验收的坑：Chrome 无头模式窗口最小约 500 CSS 宽，`--window-size=390,1400` 截出来的其实是 500 宽再裁切，`--force-device-scale-factor=2` 只会放大位图、不改变 CSS 宽度。要么用 devtools 设备仿真，要么就接受 500px 实证 + CSS 保证（560px 断点用 `grid-template-columns: repeat(4, minmax(0,1fr))`，总宽恒等于容器，390 下第四项不会被裁）。

---

## 7. 加一种榜单口径（例如「本月涨星」）

1. `domain/enums/trending_period.py` 加 `MONTHLY`
2. `tools/github_trending_scraper_tool.py` 里 Trending 页面支持 `?since=monthly`，映射到新枚举
3. `services/github/github_star_growth_service.py` 的快照差值支持按月窗口回查
4. `api/routers/github_router.py` 的 `period` 参数白名单放行
5. 前端 `GithubPeriodTabs` 增加一个 tab，`useGithubLeaderboard` 透传参数即可

新增口径的实质是「时间窗 + 数据来源」两个字段，不要把口径写死在组件里。

### 7.1 首页月度板块作为「新板块」的样板（v0.11）

`/api/highlights/monthly` + `MonthlyHotSection` 是一条完整的可复制路径：

1. 仓储层：`repositories/news_article_repository.py` 加查询（`list_top_articles` / `count_by_dimension_in_days`，统计维度走列名白名单，不拼外部字符串）；
2. 服务层：`services/highlights/monthly_highlight_service.py` 只做「取数 → 排序 → 拼可核对文案」，不调模型；
3. 契约层：`api/schemas/monthly_highlight_schemas.py` 与前端 `types/highlight.ts` 字段一一对应，口径说明字段（`basis` / `repo_note`）必须放进响应，前端不许自己猜；
4. 路由：`api/routers/monthly_highlight_router.py` 单独文件，`main.py` 注册；
5. 前端：`api/highlightApi.ts` → `hooks/useMonthlyHighlights.ts` → `components/digest/MonthlyHotSection.tsx`，挂在页面里只写一行；骨架、失败重试、窄屏堆叠都由组件自己负责。

要加「近一周最热」「某个机构专题」时，复制这条链路、换窗口参数与文案即可，不要改动日报接口。

---

## 8. 详情页、翻译、内嵌与要点溯源（v0.4 新增能力的扩展点）

v0.4 之后「外链」不再是 `<a target="_blank">`，而是一律走站内详情页。新增一类可点开的对象时，按下面的分工去加，不要绕开它自己拼一个跳转。

### 8.1 新增一类站内详情页

以「新增公司主页」为例，五步：

| 步骤 | 落点 | 说明 |
| --- | --- | --- |
| ① 数据类型 | `src/types/companyDetail.ts` | 字段与后端 schema 一一对应 |
| ② 请求 | `src/api/companyDetailApi.ts` | 只做 `fetch` + 类型标注，不写业务判断 |
| ③ 解析服务 | `backend/app/services/company/company_detail_service.py` | 聚合既有 service，任一步失败只降级不抛错 |
| ④ 端点 | `api/routers/company_router.py` | 返回聚合好的结构，前端一次请求拿全 |
| ⑤ 页面 | `src/pages/CompanyDetailPage.tsx` + `App.tsx` 注册 `/company/:key` | 左右分栏直接复用 `components/detail/DetailSplitLayout.tsx` |

`DetailSplitLayout` 只接收 `left` / `right` 两个 ReactNode：左侧放「本项目的解析」，右侧放「原文或原站内容」。手机端它自动叠成上下两段（≤1024 单列），不需要为移动端另写布局。

另外别忘了在 `components/layout/SidebarNav.tsx` 的 `SECTION_ALIASES` 里给新路由挂上高亮分组，否则从详情页返回时左侧导航会「什么都不亮」。

> v0.10 的仓库详情页是「分阶段版」的样板：它不返回聚合结构，而是 `overview → readme/issues → insight` 四段各自成接口（`api/routers/github_repo_detail_router.py`），前端用 `hooks/useRepoDetailStages.ts` 并发拉取、每块独立骨架。新增一个「内容多、来源杂」的详情页时照这个结构抄——先出毫秒级的那块，慢的各自后到，任何一块失败都只降级自己。

### 8.1.1 新增一块仓库页信息（v0.10）

想给仓库详情页加模块（比如 Release、贡献者、依赖风险），按三处改：

| 步骤 | 落点 |
| --- | --- |
| ① 取数 | `backend/app/tools/github_repo_api_tool.py` 加一个函数，限流时抛 `GithubQuotaExceeded`、404 抛 `FileNotFoundError` |
| ② 阶段 | `backend/app/services/github/stages/` 新建 `repo_<模块>_stage.py`，用 `github_repo_cache_repository` 落缓存并自己定 TTL |
| ③ 前端 | 在 `useRepoDetailStages.ts` 里并入并发组，新建 `components/github/detail/Repo<模块>Card.tsx`，在 `RepositoryDetailPage` 里占一栏 |

注意两件事：**能走 raw 通道就别走 API**（README 就是这么绕开 60 次/小时的）；**失败态要进 payload**（`state` / `note`），页面才有话可说，而不是空白。

### 8.2 新增一种可翻译的内容

`services/translation/translation_service.py` 的约定：

- `needs_translation(text)` 判定要不要翻（中文占比足够高就跳过，避免把中文再「翻」一遍）
- `translate_article(title, summary)` → 标题 + 摘要，三级降级：译文缓存 → 模型 → 机器翻译（MyMemory）→ `source="none"` 如实标注
- `translate_long_text(text)` → 正文节选，模型优先，超长自动截断到预算内
- `translate_pending(items, limit=8)` → 列表页批量补译，4 线程并发，每轮最多 8 条，剩下的回 `pending` 让前端再要一轮

新增一处「需要中文」的界面时，只需要调 `POST /api/news/translations`（ids ≤ 40），并把结果按 `article_id` 缓存进组件状态；不要在前端自己调翻译接口，会把 key 暴露到浏览器。

规则模式（没有模型）下译文标注为「机器翻译」，模型模式标注为「模型翻译」，两者都以 `source` 字段传给前端 —— 不要在没有译文时用原文摘要顶替，这是本项目反复强调的诚实降级。

### 8.2.1 正文按段滚动翻译（v0.5）

正文很长时不再一次翻全文，而是「切段 → 首屏预翻前 2 段 → 滚到哪补到哪」：

```
content_extraction_service（抓正文，最多 20000 字符）
  → content_chunk_service.split_content()（900 字一段，段落边界优先）
  → news_detail_service 首屏预翻 PREFETCH_CHUNKS 段
  → POST /api/news/{id}/content-translations {indices:[…]}（前端滚到底部时调用，≤4 段）
  → article_content_chunks 表（PK: article_id + chunk_index，带 text_hash 校验）
```

扩展要点：

- 想改段长：只动 `CHUNK_SIZE`（太小请求次数多，太大首屏慢），切分与缓存都不用改。
- 想改并发：`translate_chunks` 里 `ThreadPoolExecutor(max_workers=2)`；再高会撞模型限流。
- 想换翻译实现：`_translate_one` 内部调的是 `translate_long_text`，换供应商只改那一层。
- 缓存失效靠 `text_hash`：原文一变，`get_content_chunks` 按 hash 查不到就重翻，不需要手动清表。
- **不要在详情页接口里同步翻完所有段**：29 段一次要几十秒，用户等不到首屏。前端 `ContentTranslationReader` 在模块内部滚动续翻，未译段显示占位 + 原文。

### 8.2.1b 滚动容器约定（v0.6 起，踩过就不要再退回去）

- 外壳锁一屏：`body{overflow:hidden}` + `.app-shell{height:100dvh}`，页面本身永不滚；`.page` 是唯一外层滚动区。
- 详情页用 `.page--fill`（不滚）+ `.detail-layout--fill`（两列等高、各自滚）。
- 任何「自己滚」的容器都要标 `data-scroll-root`，懒加载组件用 `node.closest("[data-scroll-root]")` 当 `IntersectionObserver` 的 `root`；否则观察的是窗口视口，模块内滚动永远不触发。
- 续翻要双方向：已译末端进入视野 → 顺序补；滚到容器底部 → 补末尾（`runBatch` 共用，`inFlightRef` 防并发）。
- 展开式大板块不要用「内容撑高父容器」的写法，会让同级模块被压成 0 并叠字；用 `flex` 比例分配 + 子元素 `overflow-y:auto`。

### 8.2.2 AI 解读的七段结构（v0.5）

`services/insights/article_insight_service.py` 的 `INSIGHT_SYSTEM_PROMPT` 要求模型输出 `summary_zh / background_zh / key_points / why_it_matters / impact_zh / watch_items / entities`，约束是「原文没提就不要写」。要加字段：

1. 改 prompt 的字段清单与 JSON 示例；
2. `_llm_insight` 里把新字段读出来（缺字段给空值，不要抛错）；
3. `_rule_insight` 同步补空字段，保证两种模式结构一致；
4. `InsightOut` schema 与前端 `types/newsDetail.ts` 一起加；
5. `ArticleInsightPanel.tsx` 里加一个 `.insight-hero__section`。

**注意**：`build_insight` 只把 `mode=="llm"` 的结果当缓存。规则结果不写入最终缓存 —— 否则用户后来配了 key，同一篇仍永远返回规则结果（v0.5 就是踩了这个坑）。

### 8.3 新增一个可内嵌的媒体站点

`services/media/media_embed_service.py` 用一张 host → provider 的映射表决定能不能内嵌：

- 命中映射（YouTube / B站 / Spotify 等）→ 返回 `embed_url`，前端用 `<iframe>` 直接放
- 平台明令禁止内嵌（GitHub、OpenAI 博客、多数新闻站，靠 `X-Frame-Options` / `CSP frame-ancestors`）→ `can_embed=False`，前端切「该站点不允许被内嵌显示」并保留「在新窗口打开原文」
- iframe 被拒时前端有 9s 超时兜底，避免用户盯着白框

新增站点：往映射表加 host 与 `embed_url` 模板，再在 `media_embed_service` 的单元测试里加一条断言。**逐字稿类能力（视频/播客对话翻译）目前没有实现**：YouTube 在本网络 SSL 握手失败，且字幕接口需要凭据，所以 `transcript_supported` 恒为 `False` 并附原因，接第三方字幕 API 时从这里扩展。

### 8.4 要点溯源链路（TakeawayRef）

日报顶部 5 条要点不是新闻条目本身，而是「日报层结论」，所以每条都带一个 `TakeawayRef` 指回它的依据：

```
digest_summary_service（规则/模型产出 5 条要点 + refs）
  → domain/models/daily_digest.py（TakeawayRef{index, kind, news_id, repo_full_name, label}）
  → api/mappers/digest_mapper.py（透传，不做裁剪）
  → api/schemas/digest_schemas.py
  → 前端 types/digest.ts → DigestHeroCard 渲染「出处 →／仓库详情 →／榜单统计 →」
```

想让某类结论也可溯源：在 `digest_summary_service` 里填 `kind`（`news` / `repo` / `stat`）与对应 id，前端按 `kind` 选路由即可，中间层不需要改。

> 踩过的坑（v0.4 已修）：条目 id 由 `uuid4()` 生成，而 `upsert_articles` 按 URL 去重时保留的是**库里旧行**的 id，内存对象却带着新 uuid。日报快照存的是内存 id，于是详情页 404、翻译缓存也对不上。现在 `UpsertResult.id_by_url` 会把真实 id 回报给 `classify_news_node` 对齐，`article_resolver_service.resolve_article()` 再用「旧 id → 快照里的 URL → 当前行」兜底历史快照。**任何新代码只要拿 `NewsArticle` 去落库并回传 id，都必须走这条对齐链路。**

---

## 9. 提交前的自检清单

- `.venv\Scripts\python.exe -m pytest tests` 全绿（`tests/test_api_contract.py` 会拦住接口契约漂移，`tests/test_classifier_rules.py` 会拦住分类/摘要规则回退，`tests/test_article_identity.py` 会拦住条目 id 与库中行对不上，`tests/test_content_chunk_service.py` 会拦住正文切段丢字与缓存失效逻辑回退）
- 手动点开日报顶部任意一条「出处 →」和列表页任意一条「站内解读 →」，确认详情页 200 且上方 AI 解读有实质内容（返回 404 说明 id 对齐链路被破坏了）
- 配好模型后打开同一篇文章，确认顶部徽章是「模型解读」而不是「规则速览」；若仍是规则，看 `insight.note` 里写的失败原因，点「用模型重新解读」重试一次
- 详情页滚到底部，确认正文译文逐段追加（「第 N 段尚未翻译」的占位会依次被替换），刷新后同一篇应直接命中缓存
- 1440×900 下检查：整页不能滚（`body` 不动），滚的是 `.page` / `.detail-card`；内嵌被拒时右栏是收缩说明卡而不是一整屏白
- `python -m uvicorn app.main:app --port 8000` 能起，`/api/health` 返回 200，`HEAD /api/health` 也是 200，`/api/nope` 返回 JSON 404
- 手动触发一次 `/api/digest/refresh`，确认新通道出现在「数据源状态」且状态合理
- `cd frontend; npm run build` 通过（`tsc --noEmit` 会拦住类型与 schema 不一致）
- 新增图表在无动画模式下能渲染出内容
- 1440 / 860 / 500 三个宽度各扫一眼，确认没有横向溢出
