/** 公司声量条形图：今天哪几家实验室占据了最多版面 */

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CHART_CURSOR_STYLE, CHART_TOOLTIP_STYLE } from "./chartTheme";
import { useCatalogContext } from "../../context/CatalogContext";

interface CompanyBarChartProps {
  counts: Record<string, number>;
  limit?: number;
}

export function CompanyBarChart({ counts, limit = 8 }: CompanyBarChartProps) {
  const { catalog } = useCatalogContext();
  const data = Object.entries(counts)
    .sort((left, right) => right[1] - left[1])
    .slice(0, limit)
    .map(([key, value]) => {
      const company = catalog?.companies.find((option) => option.key === key);
      return {
        key,
        name: company?.label ?? key,
        color: company?.color ?? "var(--accent)",
        value,
      };
    });

  return (
    <div style={{ width: "100%", height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 8, right: 24, bottom: 8, left: 8 }}>
          <CartesianGrid horizontal={false} stroke="var(--border)" />
          <XAxis type="number" tick={{ fill: "var(--text-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis
            type="category"
            dataKey="name"
            width={120}
            tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            formatter={(value) => [`${value} 条`, "动态"]}
            contentStyle={CHART_TOOLTIP_STYLE}
            cursor={CHART_CURSOR_STYLE}
          />
          <Bar dataKey="value" radius={[0, 6, 6, 0]} barSize={14} isAnimationActive={false}>
            {data.map((entry) => (
              <Cell key={entry.key} fill={entry.color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
