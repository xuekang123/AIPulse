/** 语言分布饼图：判断这一波热度集中在什么技术栈 */

import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { CHART_TOOLTIP_STYLE } from "../charts/chartTheme";

const PALETTE = ["var(--accent)", "var(--cyan)", "#4ade80", "#f59e0b", "#f472b6", "#38bdf8", "#a3e635", "#94a3b8"];

interface LanguageDistributionChartProps {
  distribution: Record<string, number>;
}

export function LanguageDistributionChart({ distribution }: LanguageDistributionChartProps) {
  const data = Object.entries(distribution).map(([language, count]) => ({ name: language, value: count }));

  return (
    <div style={{ width: "100%", height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius={56} outerRadius={92} paddingAngle={2} isAnimationActive={false}>
            {data.map((entry, index) => (
              <Cell key={entry.name} fill={PALETTE[index % PALETTE.length]} stroke="var(--surface)" />
            ))}
          </Pie>
          <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
          <Legend wrapperStyle={{ fontSize: 12, color: "var(--text-secondary)" }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
