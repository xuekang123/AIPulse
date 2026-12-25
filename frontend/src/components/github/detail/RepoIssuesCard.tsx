/** 热门 Issue 卡：社区正在吵什么、卡在哪
 *
 * 数据状态要分清，文案不能一句「加载失败」糊过去：
 * - ok：按评论数排序的 open Issue，带标签、评论数、点赞数与作者；
 * - quota：GitHub 未配 token 时每小时 60 次用完了 —— 告诉用户什么时候恢复、怎么彻底解决；
 * - empty / failed：如实说明，并给「在 GitHub 查看 Issues」的出口。
 * 若 AI 解读里带了 issue 焦点中文注解，会在列表上方单独作为「AI 看社区关注点」展示。
 */

import { formatRelativeTime } from "../../../lib/formatters";
import type { RepoInsight, RepoIssues } from "../../../types/githubRepoDetail";

interface RepoIssuesCardProps {
  issues: RepoIssues;
  insight: RepoInsight | null;
  issuesUrl: string;
  onReload: () => void;
}

export function RepoIssuesCard({ issues, insight, issuesUrl, onReload }: RepoIssuesCardProps) {
  const focus = insight?.mode === "llm" ? insight.issues_focus : [];

  return (
    <section className="card repo-issues">
      <header className="repo-issues__head">
        <div>
          <h2 className="repo-issues__title">热门 Issue</h2>
          <span className="repo-issues__meta">
            {issues.state === "ok"
              ? `按评论数排序的 ${issues.items.length} 条 open Issue`
              : "社区讨论入口"}
          </span>
        </div>
        <div className="repo-issues__actions">
          <button type="button" className="button button--ghost button--sm" onClick={onReload}>
            重新抓取
          </button>
          <a className="button button--ghost button--sm" href={issuesUrl} target="_blank" rel="noreferrer noopener">
            在 GitHub 看 ↗
          </a>
        </div>
      </header>

      {focus.length > 0 ? (
        <div className="repo-issues__focus">
          <h3 className="repo-issues__focus-title">AI 看社区关注点</h3>
          <ul className="repo-issues__focus-list">
            {focus.map((item) => (
              <li key={item.title}>
                <span className="repo-issues__focus-topic">{item.title}</span>
                {item.why ? <span className="repo-issues__focus-why">{item.why}</span> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="repo-issues__scroll">
        {issues.items.length > 0 ? (
          <ul className="repo-issues__list">
            {issues.items.map((issue) => (
              <li key={issue.number} className="repo-issues__item">
                <a className="repo-issues__link" href={issue.url} target="_blank" rel="noreferrer noopener">
                  <span className="repo-issues__number">#{issue.number}</span>
                  <span className="repo-issues__name">{issue.title}</span>
                </a>
                <div className="repo-issues__row">
                  {issue.labels.slice(0, 4).map((label) => (
                    <span key={label} className="badge badge--outline">
                      {label}
                    </span>
                  ))}
                  <span className="repo-issues__stat">💬 {issue.comments}</span>
                  {issue.reactions > 0 ? <span className="repo-issues__stat">👍 {issue.reactions}</span> : null}
                  <span className="repo-issues__stat">
                    {issue.author ? `${issue.author} · ` : ""}
                    {issue.created_at ? formatRelativeTime(issue.created_at) : ""}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="repo-issues__empty">{issues.note || "暂时没有可展示的 Issue。"}</p>
        )}
      </div>

      {issues.state === "quota" || issues.state === "failed" ? (
        <p className="repo-issues__note">
          恢复办法：在 backend/.env 里配置 AI_PULSE_GITHUB_TOKEN（GitHub Personal Access Token，只读即可），
          配额从每小时 60 次提升到 5000 次，然后点「重新抓取」。
        </p>
      ) : null}
    </section>
  );
}
