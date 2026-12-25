/** 状态圆点：把 ok / empty / failed 语义统一成颜色 */

import { SOURCE_STATUS_LABELS } from "../../lib/labels";

const STATUS_COLORS: Record<string, string> = {
  ok: "#22c55e",
  empty: "#94a3b8",
  failed: "#ef4444",
  fallback: "#f59e0b",
};

interface StatusDotProps {
  status: string;
  showLabel?: boolean;
}

export function StatusDot({ status, showLabel = false }: StatusDotProps) {
  const color = STATUS_COLORS[status] ?? "#94a3b8";
  return (
    <span className="badge badge--outline" style={{ borderColor: `${color}55`, color }}>
      <span className="dot" style={{ background: color }} />
      {showLabel ? SOURCE_STATUS_LABELS[status] ?? status : null}
    </span>
  );
}
