/** Top10 涨星柱状图：横向条形，直观对比谁涨得最快 */

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CHART_CURSOR_STYLE, CHART_TOOLTIP_STYLE } from "../charts/chartTheme";
import type { GithubRepository } from "../../types/github";

export function StarGrowthChart({ repositories }: { repositories: GithubRepository[] }) {
  const data = repositories.slice(0, 10).map((repository) => ({
    name: repository.repo_name,
    gained: repository.stars_gained,
    fullName: repository.full_name,
  }));

  return (
    <div style={{ width: "100%", height: 340 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 8, right: 28, bottom: 8, left: 8 }}>
          <CartesianGrid horizontal={false} stroke="var(--border)" />
          <XAxis type="number" tick={{ fill: "var(--text-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis
            type="category"
            dataKey="name"
            width={150}
            tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip contentStyle={CHART_TOOLTIP_STYLE} cursor={CHART_CURSOR_STYLE} />
          <Bar dataKey="gained" name="涨星" fill="var(--accent)" radius={[0, 6, 6, 0]} barSize={14} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
