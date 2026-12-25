/** 技术栈卡：把 AI 识别的技术与「仓库自带的确定性字段」并排展示
 *
 * 两类信息分开写，避免混为一谈：
 * - AI 识别的技术栈（可能来自模型，也可能来自规则抽取，标题旁的徽标会说明）；
 * - GitHub 原字段：主语言、License、仓库体积、话题标签（这些是事实，不需要模型）。
 * 模型不可用时这里仍能显示主语言与话题，不会出现一张空白卡。
 */

import { formatNumber } from "../../../lib/formatters";
import type { RepoInsight, RepoOverview } from "../../../types/githubRepoDetail";

interface RepoTechStackCardProps {
  overview: RepoOverview;
  insight: RepoInsight | null;
  /** 解读是否已经到货：false 且未出错时显示等待文案 */
  insightPending: boolean;
}

export function RepoTechStackCard({ overview, insight, insightPending }: RepoTechStackCardProps) {
  const stack = insight?.tech_stack ?? [];
  const facts = [
    overview.language ? `主语言 ${overview.language}` : "",
    overview.license ? `License ${overview.license}` : "",
    overview.size_kb ? `仓库体积 ${formatNumber(overview.size_kb)} KB` : "",
    overview.pushed_at ? `最近推送 ${overview.pushed_at.slice(0, 10)}` : "",
  ].filter(Boolean);

  return (
    <section className="card repo-stack">
      <header className="repo-stack__head">
        <h2 className="repo-stack__title">技术栈</h2>
        <span className={insight?.mode === "llm" ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
          {insight?.mode === "llm" ? "模型识别" : "规则识别"}
        </span>
      </header>

      {stack.length > 0 ? (
        <ul className="repo-stack__list">
          {stack.map((item) => (
            <li key={`${item.name}-${item.role}`} className="repo-stack__item">
              <span className="repo-stack__name">{item.name}</span>
              {item.role ? <span className="repo-stack__role">{item.role}</span> : null}
            </li>
          ))}
        </ul>
      ) : (
        <p className="repo-stack__empty">
          {insightPending
            ? "等 AI 解读完成后，这里会列出 README 与代码里用到的语言、框架与基础设施。"
            : "README 里没有出现可识别的技术名，下面只显示 GitHub 自带字段。"}
        </p>
      )}

      {facts.length > 0 ? (
        <div className="repo-stack__facts">
          {facts.map((fact) => (
            <span key={fact} className="badge badge--outline">
              {fact}
            </span>
          ))}
        </div>
      ) : null}
    </section>
  );
}
