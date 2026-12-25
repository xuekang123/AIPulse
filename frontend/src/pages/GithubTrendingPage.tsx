/** GitHub 热榜页：日/周涨星排行 + 涨星 Top10 条形图 + 语言分布 */

import { useState } from "react";
import { TopBar } from "../components/layout/TopBar";
import { SectionHeader } from "../components/common/SectionHeader";
import { GithubPeriodTabs } from "../components/github/GithubPeriodTabs";
import { GithubLeaderboardTable } from "../components/github/GithubLeaderboardTable";
import { StarGrowthChart } from "../components/github/StarGrowthChart";
import { LanguageDistributionChart } from "../components/github/LanguageDistributionChart";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ErrorState } from "../components/common/ErrorState";
import { EmptyState } from "../components/common/EmptyState";
import { MetricTile } from "../components/common/MetricTile";
import { useGithubLeaderboard } from "../hooks/useGithubLeaderboard";
import { formatDateTime, formatNumber } from "../lib/formatters";
import type { TrendingPeriod } from "../types/github";

export function GithubTrendingPage() {
  const [period, setPeriod] = useState<TrendingPeriod>("daily");
  const { data, loading, error, reload } = useGithubLeaderboard(period);
  const repositories = data?.items ?? [];
  const totalGained = repositories.reduce((sum, repository) => sum + repository.stars_gained, 0);

  return (
    <>
      <TopBar
        title="GitHub 热榜"
        subtitle="今日 / 本周涨星排行，涨星口径区分「官方 Trending」与「star 快照实测」"
        actions={
          <>
            <GithubPeriodTabs period={period} onChange={setPeriod} />
            <button type="button" className="button button--ghost" onClick={reload} disabled={loading}>
              重新加载
            </button>
          </>
        }
      />

      <main className="page">
        {loading && !data ? <LoadingSkeleton rows={3} height={120} /> : null}
        {error ? <ErrorState message={error} onRetry={reload} /> : null}

        {!loading && !error && repositories.length === 0 ? (
          <EmptyState
            title="暂无榜单数据"
            description="请先在「每日简报」页触发一次抓取，或确认服务器能否访问 github.com/trending。"
          />
        ) : null}

        {repositories.length > 0 ? (
          <>
            <div className="metric-grid">
              <MetricTile label="入榜仓库" value={formatNumber(repositories.length)} footnote={period === "daily" ? "今日涨星榜" : "本周涨星榜"} />
              <MetricTile label="榜单总涨星" value={formatNumber(totalGained)} footnote="所有入榜仓库涨星之和" tone="good" />
              <MetricTile label="榜首涨星" value={`+${formatNumber(repositories[0].stars_gained)}`} footnote={repositories[0].full_name} tone="accent" />
              <MetricTile label="榜单快照时间" value={formatDateTime(data?.captured_at ?? "")} footnote="每次抓取都会落 star 快照" />
            </div>

            <div className="chart-grid">
              <section className="card">
                <SectionHeader title="Top10 涨星对比" hint="横向条形越长，涨得越快" />
                <StarGrowthChart repositories={repositories} />
              </section>
              <section className="card">
                <SectionHeader title="语言分布" hint="这波热度集中在哪些技术栈" />
                <LanguageDistributionChart distribution={data?.language_distribution ?? {}} />
              </section>
            </div>

            <section className="card card--flush">
              <div style={{ padding: "20px 20px 0" }}>
                <SectionHeader
                  title={period === "daily" ? "今日涨星排行" : "本周涨星排行"}
                  hint="涨星数据来自 GitHub Trending 页面，或本系统历史 star 快照的真实差值"
                />
              </div>
              <GithubLeaderboardTable repositories={repositories} period={period} />
            </section>
          </>
        ) : null}
      </main>
    </>
  );
}
