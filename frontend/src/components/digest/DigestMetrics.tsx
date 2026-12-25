/** 指标区：把日报里的关键数字集中展示，避免用户自己数列表 */

import { MetricTile } from "../common/MetricTile";
import { formatNumber } from "../../lib/formatters";
import type { DailyDigest } from "../../types/digest";

export function DigestMetrics({ digest }: { digest: DailyDigest }) {
  const officialCount = digest.stats.source_kinds.official_blog ?? 0;
  const dailyLeader = digest.github_daily[0];
  const weeklyLeader = digest.github_weekly[0];

  return (
    <div className="metric-grid">
      <MetricTile
        label="今日 AI 动态"
        value={formatNumber(digest.stats.total_news)}
        footnote={`其中官方一手 ${officialCount} 条`}
        tone="accent"
      />
      <MetricTile
        label="人物访谈 / 一手声音"
        value={formatNumber(digest.stats.interview_count)}
        footnote="创始人、员工、投资人访谈与播客"
        tone="pink"
      />
      <MetricTile
        label="GitHub 今日最强涨星"
        value={dailyLeader ? `+${formatNumber(dailyLeader.stars_gained)}` : "—"}
        footnote={dailyLeader ? dailyLeader.full_name : "暂无榜单数据"}
        tone="good"
      />
      <MetricTile
        label="GitHub 本周最强涨星"
        value={weeklyLeader ? `+${formatNumber(weeklyLeader.stars_gained)}` : "—"}
        footnote={weeklyLeader ? weeklyLeader.full_name : "暂无榜单数据"}
        tone="cyan"
      />
    </div>
  );
}
