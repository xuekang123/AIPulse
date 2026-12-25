/** 分类分布环图：一眼看出今天的信息结构（模型发布占比多少、访谈有多少） */

import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { CHART_TOOLTIP_STYLE } from "./chartTheme";
import { CATEGORY_FALLBACK_META } from "../../lib/labels";
import { useCatalogContext } from "../../context/CatalogContext";

interface CategoryDonutChartProps {
  counts: Record<string, number>;
}

export function CategoryDonutChart({ counts }: CategoryDonutChartProps) {
  const { catalog } = useCatalogContext();
  const data = Object.entries(counts).map(([key, value]) => {
    const fromCatalog = catalog?.categories.find((option) => option.key === key);
    const fallback = CATEGORY_FALLBACK_META[key as keyof typeof CATEGORY_FALLBACK_META];
    return {
      key,
      name: fromCatalog?.label ?? fallback?.label ?? key,
      color: fromCatalog?.color ?? fallback?.color ?? "#94a3b8",
      value,
    };
  });

  return (
    <div className="chart-surface" style={{ width: "100%", height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            innerRadius={58}
            outerRadius={94}
            paddingAngle={2}
            isAnimationActive={false}
          >
            {data.map((entry) => (
              <Cell key={entry.key} fill={entry.color} stroke="var(--surface)" strokeWidth={1} />
            ))}
          </Pie>
          <Tooltip formatter={(value) => [`${value} 条`, "数量"]} contentStyle={CHART_TOOLTIP_STYLE} />
          <Legend wrapperStyle={{ fontSize: 12, color: "var(--text-secondary)" }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
