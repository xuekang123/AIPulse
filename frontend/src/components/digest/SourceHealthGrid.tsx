/** 数据源健康度：按状态分组展示每个渠道的抓取结果，失败原因直接透出 */

import { StatusDot } from "../common/StatusDot";
import { formatLatency } from "../../lib/formatters";
import type { SourceStatus } from "../../types/digest";

interface SourceHealthGridProps {
  statuses: SourceStatus[];
  onlyProblems?: boolean;
}

export function SourceHealthGrid({ statuses, onlyProblems = false }: SourceHealthGridProps) {
  const visible = onlyProblems ? statuses.filter((item) => item.status !== "ok") : statuses;

  return (
    <div className="source-grid">
      {visible.map((status) => (
        <article key={`${status.source_name}-${status.source_kind}`} className="source-card">
          <div className="source-card__head">
            <StatusDot status={status.status} showLabel />
            <span>{status.source_name}</span>
          </div>
          <div className="source-card__meta">
            {status.item_count} 条 · {formatLatency(status.latency_ms)}
            {status.message ? ` · ${status.message}` : ""}
          </div>
        </article>
      ))}
    </div>
  );
}
