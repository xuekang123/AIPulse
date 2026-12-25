/** 指标卡：日报顶部的关键数字，附带一行解释文案。
 *
 * 数字配色用语义 tone 而不是写死 hex——深色/浅色主题各自有一套对比度足够的色值。
 */

export type MetricTone = "accent" | "pink" | "good" | "cyan";

interface MetricTileProps {
  label: string;
  value: string | number;
  footnote?: string;
  tone?: MetricTone;
}

export function MetricTile({ label, value, footnote, tone }: MetricTileProps) {
  return (
    <div className="metric-tile">
      <span className="metric-tile__label">{label}</span>
      <span className={`metric-tile__value${tone ? ` metric-tile__value--${tone}` : ""}`}>{value}</span>
      {footnote ? <span className="metric-tile__footnote">{footnote}</span> : null}
    </div>
  );
}
