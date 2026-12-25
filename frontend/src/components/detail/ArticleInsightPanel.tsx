/** AI 解读大板块：整页最宽的一块，包含概述、背景、关键点、为什么重要、影响面与后续观察
 *
 * 布局刻意给足面积：解读是本项目的核心价值，塞在窄栏里只能看两行，读者没法真正「想清楚」。
 * 但它默认折叠成一个「摘要预览」（约 176px，底部渐隐 + 向下箭头）：一进来就占掉半屏会把下面的
 * 译文与原站窗口挤没，用户其实要先判断「这篇值不值得读」。点开后才铺满，展开态自身内部滚动，
 * 不把整页顶下去。展开/收起由父页面控制（父页面要据此调整下方分栏高度）。
 * 规则模式下如实标注「结构化速览」，并提供「用模型重新解读」的入口，不假装是 AI 写的。
 */

import { ChevronIcon } from "../common/ChevronIcon";
import type { ArticleInsight } from "../../types/newsDetail";

interface ArticleInsightPanelProps {
  insight: ArticleInsight;
  /** 是否展开完整解读（受控） */
  expanded: boolean;
  onToggle: () => void;
  /** 模型是否可用（由详情页传 insight.mode 推导即可，这里显式传便于文案准确） */
  onReanalyze?: () => void;
  reanalyzing?: boolean;
}

export function ArticleInsightPanel({
  insight,
  expanded,
  onToggle,
  onReanalyze,
  reanalyzing,
}: ArticleInsightPanelProps) {
  const isLlm = insight.mode === "llm";
  const hasEntities =
    insight.entities.companies.length + insight.entities.products.length + insight.entities.numbers.length > 0;
  const hasSections =
    Boolean(insight.background_zh) ||
    insight.key_points.length > 0 ||
    Boolean(insight.why_it_matters) ||
    Boolean(insight.impact_zh) ||
    insight.watch_items.length > 0;

  return (
    <section className={`insight-hero card ${expanded ? "insight-hero--expanded" : "insight-hero--collapsed"}`}>
      <header className="insight-hero__head">
        <div>
          <h2 className="insight-hero__title">{isLlm ? "AI 解读" : "结构化速览"}</h2>
          <p className="insight-hero__subtitle">
            {isLlm
              ? `由 ${insight.model || "模型"} 基于原文生成：概述、背景、影响与后续观察，均以原文为据`
              : "规则抽取的机构、来源、数字与专有名词，不是 AI 解读"}
          </p>
        </div>
        <div className="insight-hero__actions">
          <span className={isLlm ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
            {isLlm ? "模型解读" : "规则速览"}
          </span>
          {onReanalyze ? (
            <button type="button" className="button button--ghost" onClick={onReanalyze} disabled={reanalyzing}>
              {reanalyzing ? "重新解读中 …" : "用模型重新解读"}
            </button>
          ) : null}
        </div>
      </header>

      <div className="insight-hero__body">
        {insight.summary_zh ? (
          <p className="insight-hero__lead">{insight.summary_zh}</p>
        ) : (
          <p className="insight-hero__lead insight-hero__lead--muted">
            这篇还没有可用的解读正文；点「用模型重新解读」，或在右上角「模型配置」里填好 key 后再试。
          </p>
        )}

        <div className="insight-hero__grid">
          {insight.background_zh ? (
            <article className="insight-hero__section">
              <h3 className="insight-hero__section-title">背景</h3>
              <p className="insight-hero__text">{insight.background_zh}</p>
            </article>
          ) : null}

          {insight.key_points.length > 0 ? (
            <article className="insight-hero__section">
              <h3 className="insight-hero__section-title">关键点</h3>
              <ul className="insight-hero__points">
                {insight.key_points.map((point) => (
                  <li key={point}>{point}</li>
                ))}
              </ul>
            </article>
          ) : null}

          {insight.why_it_matters ? (
            <article className="insight-hero__section insight-hero__section--accent">
              <h3 className="insight-hero__section-title">为什么重要</h3>
              <p className="insight-hero__text">{insight.why_it_matters}</p>
            </article>
          ) : null}

          {insight.impact_zh ? (
            <article className="insight-hero__section">
              <h3 className="insight-hero__section-title">影响面</h3>
              <p className="insight-hero__text">{insight.impact_zh}</p>
            </article>
          ) : null}

          {insight.watch_items.length > 0 ? (
            <article className="insight-hero__section">
              <h3 className="insight-hero__section-title">后续观察</h3>
              <ul className="insight-hero__watch">
                {insight.watch_items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          ) : null}
        </div>

        {hasEntities ? (
          <div className="insight-hero__entities">
            {[...insight.entities.companies, ...insight.entities.products, ...insight.entities.numbers]
              .slice(0, 16)
              .map((entity) => (
                <span key={entity} className="entity-chip">
                  {entity}
                </span>
              ))}
          </div>
        ) : null}

        {insight.note ? <p className="insight-hero__note">{insight.note}</p> : null}

        {expanded ? null : <span className="insight-hero__fade" aria-hidden="true" />}
      </div>

      {hasSections ? (
        <button
          type="button"
          className="insight-hero__toggle"
          aria-expanded={expanded}
          onClick={onToggle}
        >
          <span>{expanded ? "收起解读，回到译文" : "展开完整解读"}</span>
          <ChevronIcon direction={expanded ? "up" : "down"} className="insight-hero__toggle-arrow" />
        </button>
      ) : null}
    </section>
  );
}
