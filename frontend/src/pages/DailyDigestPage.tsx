/** 每日简报页：头条结论 + 指标 + 图表 + 重点动态 + GitHub 双榜 + 采集轨迹 */

import { Link } from "react-router-dom";
import { TopBar } from "../components/layout/TopBar";
import { SectionHeader } from "../components/common/SectionHeader";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ErrorState } from "../components/common/ErrorState";
import { EmptyState } from "../components/common/EmptyState";
import { DigestHeroCard } from "../components/digest/DigestHeroCard";
import { MonthlyHotSection } from "../components/digest/MonthlyHotSection";
import { DigestMetrics } from "../components/digest/DigestMetrics";
import { AgentTraceTimeline } from "../components/digest/AgentTraceTimeline";
import { SourceHealthGrid } from "../components/digest/SourceHealthGrid";
import { CategoryDonutChart } from "../components/charts/CategoryDonutChart";
import { CompanyBarChart } from "../components/charts/CompanyBarChart";
import { NewsCompactRow } from "../components/news/NewsCompactRow";
import { GithubMiniLeaderboard } from "../components/github/GithubMiniLeaderboard";
import { useDailyDigest } from "../hooks/useDailyDigest";
import { useNewsTranslations } from "../hooks/useNewsTranslations";
import { useState } from "react";

export function DailyDigestPage() {
  /** 空字符串代表「最新」，否则查看该日期的历史快照 */
  const [selectedDate, setSelectedDate] = useState("");
  const { digest, loading, error, reload, refresh, refreshMessage, isRefreshing, availableDates } =
    useDailyDigest(selectedDate || undefined);
  // 今日重点动态也显示中文标题：复用列表页的增量补译，不影响英文原文兜底
  const topNews = digest ? digest.news.slice(0, 10) : [];
  const { translations } = useNewsTranslations(topNews.map((article) => article.id));

  return (
    <>
      <TopBar
        title="每日简报"
        subtitle="一天之内值得知道的 AI 进展，以及 GitHub 上正在起飞的项目"
        actions={
          <>
            {availableDates.length > 1 ? (
              <select
                className="select"
                value={selectedDate}
                onChange={(event) => setSelectedDate(event.target.value)}
                aria-label="选择日报日期"
              >
                <option value="">最新一期</option>
                {availableDates.map((date) => (
                  <option key={date} value={date}>
                    {date}
                  </option>
                ))}
              </select>
            ) : null}
            <button type="button" className="button button--ghost" onClick={reload} disabled={loading}>
              重新加载
            </button>
            <button type="button" className="button" onClick={() => refresh()} disabled={isRefreshing}>
              {isRefreshing ? "刷新中 …" : "抓取最新"}
            </button>
          </>
        }
      />

      <main className="page">
        {loading && !digest ? <LoadingSkeleton rows={2} height={180} /> : null}

        {error && !digest ? (
          <ErrorState message={`${error}。首次使用请点击「抓取最新」，后端会把抓取、打分、成稿一次跑完。`} onRetry={reload} />
        ) : null}

        {!loading && !error && !digest ? (
          <EmptyState
            title={selectedDate ? `${selectedDate} 没有日报` : "还没有日报"}
            description={selectedDate ? "换一个日期，或回到「最新一期」。" : "点击下面的按钮触发一次完整流水线（约 20~60 秒）"}
            action={
              <button type="button" className="button button--primary" onClick={() => refresh()}>
                立即生成
              </button>
            }
          />
        ) : null}

        {digest ? (
          <>
            <DigestHeroCard
              digest={digest}
              onRefresh={() => refresh()}
              isRefreshing={isRefreshing}
              refreshMessage={refreshMessage}
            />

            {/* 月度回顾：紧接今日结论，独立请求（失败也不影响日报主体） */}
            <MonthlyHotSection />

            <DigestMetrics digest={digest} />

            <div className="chart-grid">
              <section className="card">
                <SectionHeader title="今日信息结构" hint="按分类统计的条目占比" />
                <CategoryDonutChart counts={digest.stats.category_counts} />
              </section>
              <section className="card">
                <SectionHeader title="公司声量" hint="谁占据了今天的版面" />
                <CompanyBarChart counts={digest.stats.company_counts} />
              </section>
            </div>

            <div className="split-grid">
              <section className="card">
                <SectionHeader
                  title="今日重点动态"
                  hint="按重要度排序"
                  action={
                    <Link className="link-button" to="/news">
                      查看全部 {digest.stats.total_news} 条 →
                    </Link>
                  }
                />
                <div>
                  {digest.news.slice(0, 10).map((article, index) => (
                    <NewsCompactRow
                      key={article.id}
                      article={article}
                      index={index + 1}
                      translation={translations[article.id]}
                    />
                  ))}
                </div>
              </section>

              <div style={{ display: "grid", gap: 24 }}>
                <section className="card">
                  <SectionHeader title="GitHub 今日涨星 Top5" hint="官方 Trending 口径" />
                  <GithubMiniLeaderboard repositories={digest.github_daily} />
                </section>
                <section className="card">
                  <SectionHeader title="本周涨星 Top5" hint="近 7 天累计" />
                  <GithubMiniLeaderboard repositories={digest.github_weekly} />
                </section>
              </div>
            </div>

            <div className="split-grid">
              <section className="card">
                <SectionHeader title="采集轨迹" hint="LangGraph 每个节点实际做了什么" />
                <AgentTraceTimeline trace={digest.agent_trace} llmModel={digest.llm_model} />
              </section>
              <section className="card">
                <SectionHeader
                  title="异常数据源"
                  hint="失败原因直接透出"
                  action={
                    <Link className="link-button" to="/sources">
                      全部状态 →
                    </Link>
                  }
                />
                {digest.source_statuses.some((status) => status.status !== "ok") ? (
                  <SourceHealthGrid statuses={digest.source_statuses} onlyProblems />
                ) : (
                  <p className="section-header__hint">本次所有数据源均正常返回。</p>
                )}
              </section>
            </div>
          </>
        ) : null}
      </main>
    </>
  );
}
