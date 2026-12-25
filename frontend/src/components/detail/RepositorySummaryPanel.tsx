/** 左侧「仓库速览」：把涨星榜单里的一行展开成可判断的详情（口径与来源都写清楚） */

import { GROWTH_SOURCE_LABELS, PERIOD_LABELS } from "../../lib/labels";
import { formatCompactNumber, formatNumber } from "../../lib/formatters";
import type { GithubRepository } from "../../types/github";

export function RepositorySummaryPanel({ repository }: { repository: GithubRepository }) {
  const metrics = [
    { label: "总星标", value: formatCompactNumber(repository.stars) },
    { label: PERIOD_LABELS[repository.period], value: `+${formatNumber(repository.stars_gained)}` },
    { label: "日均涨星", value: formatNumber(repository.stars_per_day) },
    { label: "Fork", value: formatCompactNumber(repository.forks) },
  ];

  return (
    <div className="analysis">
      <div className="analysis__badges">
        <span className="badge badge--outline">{repository.language ?? "语言未标注"}</span>
        <span className="badge badge--summary-llm">{GROWTH_SOURCE_LABELS[repository.growth_source]}</span>
        {repository.rank ? <span className="badge badge--outline">榜单第 {repository.rank} 名</span> : null}
        <span className="badge badge--outline">{PERIOD_LABELS[repository.period]}</span>
      </div>

      <h2 className="analysis__title">{repository.full_name}</h2>
      <p className="analysis__paragraph">{repository.description || "作者没有填写项目简介。"}</p>

      <div className="repo-metrics">
        {metrics.map((metric) => (
          <div key={metric.label} className="repo-metrics__item">
            <span className="repo-metrics__label">{metric.label}</span>
            <span className="repo-metrics__value">{metric.value}</span>
          </div>
        ))}
      </div>

      {repository.topics.length > 0 ? (
        <div className="analysis__entities">
          {repository.topics.slice(0, 12).map((topic) => (
            <span key={topic} className="entity-chip">
              #{topic}
            </span>
          ))}
        </div>
      ) : null}

      <section className="analysis__block">
        <h3 className="analysis__block-title">数据口径</h3>
        <p className="analysis__paragraph">
          涨星数来自 {GROWTH_SOURCE_LABELS[repository.growth_source]}：官方 Trending 页给的是「今日 / 本周新增星标」，
          快照实测则是本项目两次抓取之间的差值，新建仓库会额外标注估算。总星与 Fork 取抓取时刻的仓库计数，
          与 GitHub 页面可能有分钟级差异。
        </p>
        <p className="analysis__note">项目简介为 GitHub 原描述，未做改写；右侧是 GitHub 仓库页（该站点禁止 iframe 内嵌时会给出提示）。</p>
      </section>
    </div>
  );
}
