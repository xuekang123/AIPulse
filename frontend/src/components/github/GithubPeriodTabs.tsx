/** 榜单周期切换：日榜 / 周榜 */

import type { TrendingPeriod } from "../../types/github";

interface GithubPeriodTabsProps {
  period: TrendingPeriod;
  onChange: (period: TrendingPeriod) => void;
}

const OPTIONS: { value: TrendingPeriod; label: string }[] = [
  { value: "daily", label: "今日涨星榜" },
  { value: "weekly", label: "本周涨星榜" },
];

export function GithubPeriodTabs({ period, onChange }: GithubPeriodTabsProps) {
  return (
    <div className="tabs" role="tablist" aria-label="榜单周期">
      {OPTIONS.map((option) => (
        <button
          key={option.value}
          type="button"
          role="tab"
          aria-selected={period === option.value}
          className={`tabs__item${period === option.value ? " tabs__item--active" : ""}`}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
