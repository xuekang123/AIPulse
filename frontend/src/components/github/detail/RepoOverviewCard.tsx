/** 仓库概览头卡：把「它是什么 + 现在多热」压在一屏内可读的区域
 *
 * 数据分两源：榜单（一定有）与 GitHub 元信息（可能被限流）。
 * 因此字段可能为空 —— 空值统一显示「—」，并在底部如实写出这次缺了什么（profile_note），
 * 不用占位数字假装有数据。
 */

import { formatCompactNumber, formatDate, formatNumber, formatRelativeTime } from "../../../lib/formatters";
import { GROWTH_SOURCE_LABELS, PERIOD_LABELS } from "../../../lib/labels";
import type { RepoOverview } from "../../../types/githubRepoDetail";

interface RepoOverviewCardProps {
  overview: RepoOverview;
  onOpenGithub: () => void;
}

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="repo-overview__metric">
      <span className="repo-overview__metric-label">{label}</span>
      <span className="repo-overview__metric-value">{value}</span>
      {hint ? <span className="repo-overview__metric-hint">{hint}</span> : null}
    </div>
  );
}

export function RepoOverviewCard({ overview, onOpenGithub }: RepoOverviewCardProps) {
  const daily = overview.daily;
  const weekly = overview.weekly;
  const initial = overview.repo_name.slice(0, 1).toUpperCase();

  return (
    <section className="card repo-overview">
      <div className="repo-overview__head">
        {overview.owner_avatar ? (
          <img className="repo-overview__avatar" src={overview.owner_avatar} alt={`${overview.owner} 头像`} />
        ) : (
          <span className="repo-overview__avatar repo-overview__avatar--letter" aria-hidden="true">
            {initial}
          </span>
        )}

        <div className="repo-overview__identity">
          <div className="repo-overview__badges">
            <span className="badge badge--outline">{overview.language ?? "语言未标注"}</span>
            {overview.license ? <span className="badge badge--outline">{overview.license}</span> : null}
            {overview.archived ? <span className="badge badge--summary-excerpt">已归档</span> : null}
            {daily?.rank ? <span className="badge badge--summary-llm">日榜第 {daily.rank} 名</span> : null}
            {weekly?.rank ? <span className="badge badge--summary-llm">周榜第 {weekly.rank} 名</span> : null}
          </div>
          <h1 className="repo-overview__name">
            <span className="repo-overview__owner">{overview.owner}/</span>
            {overview.repo_name}
          </h1>
          <p className="repo-overview__desc">{overview.description || "作者没有填写项目简介。"}</p>
          {overview.topics.length > 0 ? (
            <div className="repo-overview__topics">
              {overview.topics.slice(0, 10).map((topic) => (
                <span key={topic} className="entity-chip">
                  #{topic}
                </span>
              ))}
            </div>
          ) : null}
        </div>

        <div className="repo-overview__actions">
          <button type="button" className="button" onClick={onOpenGithub}>
            在 GitHub 打开 ↗
          </button>
          {overview.homepage ? (
            <a className="button button--ghost" href={overview.homepage} target="_blank" rel="noreferrer noopener">
              项目官网 ↗
            </a>
          ) : null}
        </div>
      </div>

      <div className="repo-overview__metrics">
        <Metric label="总星标" value={formatCompactNumber(overview.stars)} hint={formatNumber(overview.stars)} />
        <Metric
          label={PERIOD_LABELS.daily}
          value={daily ? `+${formatNumber(daily.stars_gained)}` : "—"}
          hint={daily ? GROWTH_SOURCE_LABELS[daily.growth_source as keyof typeof GROWTH_SOURCE_LABELS] : "未进日榜"}
        />
        <Metric
          label={PERIOD_LABELS.weekly}
          value={weekly ? `+${formatNumber(weekly.stars_gained)}` : "—"}
          hint={weekly ? GROWTH_SOURCE_LABELS[weekly.growth_source as keyof typeof GROWTH_SOURCE_LABELS] : "未进周榜"}
        />
        <Metric label="Fork" value={formatCompactNumber(overview.forks)} />
        <Metric
          label="Open Issues"
          value={overview.open_issues === null ? "—" : formatNumber(overview.open_issues)}
          hint={overview.open_issues === null ? "GitHub 元信息未取到" : undefined}
        />
        <Metric label="最近推送" value={overview.pushed_at ? formatRelativeTime(overview.pushed_at) : "—"} />
        <Metric
          label="创建于"
          value={overview.created_at ? formatDate(overview.created_at) : "—"}
          hint={overview.watchers !== null ? `Watch ${formatNumber(overview.watchers)}` : undefined}
        />
      </div>

      <p className="repo-overview__note">
        榜单口径：数据来自 {overview.digest_date} 的日报（{formatRelativeTime(overview.digest_generated_at)}生成）。
        {overview.profile_source === "github_api"
          ? " 创建时间、License、Issue 总数与最近推送来自 GitHub 接口。"
          : " 当前只有榜单字段，GitHub 元信息缺失。"}
        {overview.profile_note ? ` ${overview.profile_note}` : ""}
      </p>
    </section>
  );
}
