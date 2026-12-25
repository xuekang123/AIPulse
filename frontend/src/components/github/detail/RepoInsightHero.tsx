/** 仓库 AI 解读：默认折叠成「一句话定位 + 开头几行」，点开才铺满
 *
 * 页面要在一屏内回答「这项目干什么用的」，所以解读放在左栏最上面，但默认不抢空间：
 * 折叠态约 176px（一句话 + 一部分正文）+ 底部渐隐 + 向下箭头；展开后正文在卡内滚动，
 * 左栏跟着滚，页面本身不滚动（延续 v0.6 的布局约定）。
 * 规则模式下如实标注「结构化抽取」，并给「重新解读」入口。
 */

import { ChevronIcon } from "../../common/ChevronIcon";
import type { RepoInsight } from "../../../types/githubRepoDetail";

interface RepoInsightHeroProps {
  insight: RepoInsight;
  expanded: boolean;
  onToggle: () => void;
  onRegenerate: () => void;
  regenerating: boolean;
}

export function RepoInsightHero({ insight, expanded, onToggle, onRegenerate, regenerating }: RepoInsightHeroProps) {
  const isLlm = insight.mode === "llm";
  const hasSections =
    Boolean(insight.what_it_does) ||
    Boolean(insight.problem_solved) ||
    Boolean(insight.architecture_zh) ||
    Boolean(insight.impact_zh) ||
    insight.who_should_use.length > 0 ||
    insight.quick_start.length > 0 ||
    insight.risks.length > 0;

  return (
    <section className={`card repo-insight ${expanded ? "repo-insight--expanded" : "repo-insight--collapsed"}`}>
      <header className="repo-insight__head">
        <div>
          <h2 className="repo-insight__title">{isLlm ? "AI 解读" : "结构化速读"}</h2>
          <p className="repo-insight__subtitle">
            {isLlm
              ? `由 ${insight.model || "模型"} 依据 README、仓库元信息与 Issue 生成：做了什么、用了什么技术、影响谁`
              : "规则抽取：项目描述原文、README 里出现的技术名与安装命令，不是 AI 解读"}
          </p>
        </div>
        <div className="repo-insight__actions">
          {insight.maturity_level ? (
            <span className="badge badge--outline">成熟度：{insight.maturity_level}</span>
          ) : null}
          <span className={isLlm ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
            {isLlm ? "模型解读" : "规则速读"}
          </span>
          <button type="button" className="button button--ghost button--sm" onClick={onRegenerate} disabled={regenerating}>
            {regenerating ? "重新解读中 …" : "重新解读"}
          </button>
        </div>
      </header>

      <div className="repo-insight__body">
        {insight.one_liner ? <p className="repo-insight__lead">{insight.one_liner}</p> : null}

        <div className="repo-insight__grid">
          {insight.what_it_does ? (
            <article className="repo-insight__section">
              <h3 className="repo-insight__section-title">它做了什么</h3>
              <p className="repo-insight__text">{insight.what_it_does}</p>
            </article>
          ) : null}

          {insight.problem_solved ? (
            <article className="repo-insight__section">
              <h3 className="repo-insight__section-title">解决了什么问题</h3>
              <p className="repo-insight__text">{insight.problem_solved}</p>
            </article>
          ) : null}

          {insight.architecture_zh ? (
            <article className="repo-insight__section">
              <h3 className="repo-insight__section-title">架构与关键流程</h3>
              <p className="repo-insight__text">{insight.architecture_zh}</p>
            </article>
          ) : null}

          {insight.impact_zh ? (
            <article className="repo-insight__section repo-insight__section--accent">
              <h3 className="repo-insight__section-title">影响范围</h3>
              <p className="repo-insight__text">{insight.impact_zh}</p>
            </article>
          ) : null}

          {insight.who_should_use.length > 0 ? (
            <article className="repo-insight__section">
              <h3 className="repo-insight__section-title">适合谁用</h3>
              <ul className="repo-insight__list">
                {insight.who_should_use.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          ) : null}

          {insight.quick_start.length > 0 ? (
            <article className="repo-insight__section">
              <h3 className="repo-insight__section-title">上手步骤</h3>
              <ol className="repo-insight__list repo-insight__list--ordered">
                {insight.quick_start.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ol>
            </article>
          ) : null}

          {insight.risks.length > 0 ? (
            <article className="repo-insight__section">
              <h3 className="repo-insight__section-title">风险与门槛</h3>
              <ul className="repo-insight__list repo-insight__list--warn">
                {insight.risks.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          ) : null}
        </div>

        {insight.maturity_reason ? (
          <p className="repo-insight__text repo-insight__text--muted">成熟度依据：{insight.maturity_reason}</p>
        ) : null}

        {insight.keywords.length > 0 ? (
          <div className="repo-insight__chips">
            {insight.keywords.map((keyword) => (
              <span key={keyword} className="entity-chip">
                {keyword}
              </span>
            ))}
          </div>
        ) : null}

        {insight.note ? <p className="repo-insight__note">{insight.note}</p> : null}

        {expanded ? null : <span className="repo-insight__fade" aria-hidden="true" />}
      </div>

      {hasSections ? (
        <button type="button" className="repo-insight__toggle" aria-expanded={expanded} onClick={onToggle}>
          <span>{expanded ? "收起解读" : "展开完整解读"}</span>
          <ChevronIcon direction={expanded ? "up" : "down"} className="repo-insight__toggle-arrow" />
        </button>
      ) : null}
    </section>
  );
}
