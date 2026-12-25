/** 重要度条：把 0-100 的评分可视化，附带等级文案 */

import { describeImportance } from "../../lib/labels";

interface ImportanceMeterProps {
  score: number;
  showLabel?: boolean;
}

export function ImportanceMeter({ score, showLabel = true }: ImportanceMeterProps) {
  const level = describeImportance(score);
  return (
    <span className="importance-meter">
      <span className="importance-meter__track">
        <span
          className="importance-meter__fill"
          style={{ width: `${Math.min(100, Math.max(6, score))}%`, background: level.color }}
        />
      </span>
      {showLabel ? `${level.label} · ${score}` : score}
    </span>
  );
}
