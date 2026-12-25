/** 数据源状态页：服务健康度、每个渠道的抓取结果与数据口径说明 */

import { TopBar } from "../components/layout/TopBar";
import { SectionHeader } from "../components/common/SectionHeader";
import { SourceHealthGrid } from "../components/digest/SourceHealthGrid";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ErrorState } from "../components/common/ErrorState";
import { EmptyState } from "../components/common/EmptyState";
import { useHealthStatus } from "../hooks/useHealthStatus";
import { useDailyDigest } from "../hooks/useDailyDigest";
import { formatDateTime } from "../lib/formatters";

const CALIBER_NOTES: { title: string; body: string }[] = [
  {
    title: "涨星三口径",
    body:
      "「官方 Trending」直接取 GitHub 页面当天/本周的涨星数；「快照实测」是用本系统历史 star 快照相减得到的真实增量；" +
      "「新建仓库估算」是 Search API 兜底时用总星数近似窗口期涨幅。当日榜单会冻结在快照表里，同一天反复打开数值不会跳变。",
  },
  {
    title: "收录窗口",
    body:
      "新闻按近 24 小时收录；官方博客放宽到 72 小时（大厂官方 feed 不是日更，24 小时常常一条没有）；" +
      "人物访谈放宽到 7 天（播客是周更节奏）。三个窗口都会在日报顶部标注，不做含糊的「今日全部」。",
  },
  {
    title: "摘要口径",
    body:
      "只有模型（OpenAI 兼容接口或本机 Ollama）真正生成的中文总结才会标「AI 摘要」；未配置模型时展示原文摘录并明确标注，" +
      "不会把原文截断伪装成 AI 总结。",
  },
  {
    title: "访谈判定",
    body:
      "来源必须是访谈渠道（播客 / 对话专栏）且标题带访谈语义，才算「一手人物声音」；只按来源分类会把公司公告误标成访谈。",
  },
  {
    title: "重要度打分",
    body:
      "渠道优先级 + 访谈/官方加成 + 关键词信号 − 时间衰减，归一到 0~100；只用于帮你先看重点，不代表对新闻价值的判断。",
  },
];

export function DataSourcesPage() {
  const health = useHealthStatus();
  const { digest, refresh, isRefreshing } = useDailyDigest();

  return (
    <>
      <TopBar
        title="数据源状态"
        subtitle="判断今天的数据是否可信：哪些源正常、哪些失败、涨星是怎么算出来的"
        actions={
          <button type="button" className="button" onClick={() => refresh()} disabled={isRefreshing}>
            {isRefreshing ? "抓取中 …" : "重新抓取"}
          </button>
        }
      />

      <main className="page">
        {health.loading && !health.data ? <LoadingSkeleton rows={2} height={140} /> : null}
        {health.error ? <ErrorState message={health.error} onRetry={health.reload} /> : null}

        {health.data ? (
          <section className="card">
            <SectionHeader title="后端运行状态" hint="来自 GET /api/health" />
            <table className="kv-table">
              <tbody>
                <tr>
                  <td>服务</td>
                  <td>
                    {health.data.app} v{health.data.version} · {health.data.status}
                  </td>
                </tr>
                <tr>
                  <td>数据库文件</td>
                  <td>{health.data.database_file}</td>
                </tr>
                <tr>
                  <td>累计新闻</td>
                  <td>
                    {health.data.news_total} 条（新闻窗口 {health.data.news_window_hours}h / 访谈窗口{" "}
                    {health.data.interview_window_hours}h）
                  </td>
                </tr>
                <tr>
                  <td>摘要模型</td>
                  <td>
                    {health.data.llm_ready ? (
                      <>
                        {health.data.llm_provider} · {health.data.llm_model}（已接入，条目摘要为模型生成）
                      </>
                    ) : (
                      <>未启用（{health.data.llm_note || "未探测到可用模型"}）· 当前展示原文摘录</>
                    )}
                  </td>
                </tr>
                <tr>
                  <td>Google News 通道</td>
                  <td>
                    {health.data.google_news_enabled ? "已启用" : "未启用"}
                    {health.data.google_news_note ? `（探测结果：${health.data.google_news_note}）` : ""}
                  </td>
                </tr>
                <tr>
                  <td>定时刷新</td>
                  <td>{health.data.scheduler_enabled ? "已开启" : "已关闭"}</td>
                </tr>
                <tr>
                  <td>最近日报</td>
                  <td>
                    {health.data.latest_digest_date ?? "暂无"} ·{" "}
                    {formatDateTime(health.data.latest_digest_generated_at ?? "")}
                  </td>
                </tr>
                <tr>
                  <td>刷新任务</td>
                  <td>{health.data.refresh_running ? "正在运行" : "空闲"}</td>
                </tr>
              </tbody>
            </table>
          </section>
        ) : null}

        <section className="card">
          <SectionHeader title="各渠道抓取结果" hint={`共 ${digest?.source_statuses.length ?? 0} 个通道`} />
          {digest ? (
            <SourceHealthGrid statuses={digest.source_statuses} />
          ) : (
            <EmptyState title="还没有抓取记录" description="先点击右上角「重新抓取」跑一次流水线" />
          )}
        </section>

        <section className="card">
          <SectionHeader title="数据口径说明" hint="看数之前先看这里" />
          <ul className="trace-list">
            {CALIBER_NOTES.map((note, index) => (
              <li key={note.title} className="trace-list__item">
                <span className="trace-list__index">{String(index + 1).padStart(2, "0")}</span>
                <span>
                  <strong>{note.title}：</strong>
                  {note.body}
                </span>
              </li>
            ))}
          </ul>
        </section>
      </main>
    </>
  );
}
