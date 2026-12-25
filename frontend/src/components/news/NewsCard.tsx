/** 新闻卡片：中文标题（译文优先）/ 公司 / 分类 / 渠道 / 重要度 / 摘要，点击进入站内详情页
 *
 * 卡片本身不再直跳原站：全站统一走 /article/:id，由详情页左侧给译文与解读、右侧内嵌原页。
 */

import { Link } from "react-router-dom";

import { CompanyBadge } from "../common/CompanyBadge";
import { ImportanceMeter } from "../common/ImportanceMeter";
import { CATEGORY_FALLBACK_META, SOURCE_KIND_LABELS } from "../../lib/labels";
import { formatRelativeTime } from "../../lib/formatters";
import { useCatalogContext } from "../../context/CatalogContext";
import type { NewsArticle } from "../../types/news";
import type { ArticleTranslationItem } from "../../types/newsDetail";

interface NewsCardProps {
  article: NewsArticle;
  /** 列表页异步补译的结果；未到货时展示英文原文，不做假占位 */
  translation?: ArticleTranslationItem;
}

const TRANSLATION_SOURCE_LABELS: Record<string, string> = {
  llm: "模型翻译",
  machine: "机器翻译",
};

export function NewsCard({ article, translation }: NewsCardProps) {
  const { catalog } = useCatalogContext();
  const categoryMeta =
    catalog?.categories.find((option) => option.key === article.category) ??
    CATEGORY_FALLBACK_META[article.category];

  const titleZh = translation?.title_zh ?? "";
  const summaryZh = translation?.summary_zh ?? "";
  const hasTranslation = Boolean(titleZh);
  const displayTitle = titleZh || article.title;

  // 摘要双轨：中文译文 → 模型摘要 → 原文摘录（并明确标注不是 AI 总结）
  const hasModelSummary = article.summary_mode === "llm" && Boolean(article.ai_summary);
  const bodyText = summaryZh || (hasModelSummary ? article.ai_summary : article.raw_snippet);
  const bodyIsTranslated = Boolean(summaryZh);
  const bodyIsAi = bodyIsTranslated || hasModelSummary;

  const ageHours = (Date.now() - new Date(article.published_at).getTime()) / 3_600_000;
  const isOlderThanWindow = Number.isFinite(ageHours) && ageHours > 24;

  return (
    <article className="news-card" style={{ borderLeftColor: article.company_color }}>
      <div className="news-card__head">
        <CompanyBadge label={article.company_label} color={article.company_color} />
        <span className="badge" style={{ background: `${categoryMeta.color}1a`, color: categoryMeta.color }}>
          {categoryMeta.label}
        </span>
        <span className="badge badge--outline">{SOURCE_KIND_LABELS[article.source_kind]}</span>
        {article.source_kind === "interview" ? <span className="badge badge--interview">一手人物声音</span> : null}
        {hasTranslation ? (
          <span className="badge badge--summary-llm">{TRANSLATION_SOURCE_LABELS[translation?.source ?? ""] ?? "中文译文"}</span>
        ) : null}
        {bodyIsAi ? (
          <span className="badge badge--summary-llm">AI 摘要</span>
        ) : (
          <span className="badge badge--summary-excerpt">原文摘录</span>
        )}
        {isOlderThanWindow ? <span className="badge badge--stale">历史条目</span> : null}
        {article.is_stale_snapshot ? <span className="badge badge--stale">历史快照</span> : null}
        <span style={{ marginLeft: "auto" }}>{formatRelativeTime(article.published_at)}</span>
      </div>

      <Link className="news-card__title" to={`/article/${article.id}`}>
        {displayTitle}
      </Link>
      {hasTranslation ? <p className="news-card__original-title">{article.title}</p> : null}

      {bodyText ? (
        <p className={bodyIsAi ? "news-card__summary" : "news-card__summary news-card__summary--excerpt"}>
          {bodyIsAi ? null : <span className="news-card__summary-tag">原文</span>}
          {bodyText}
        </p>
      ) : null}

      <div className="news-card__footer">
        <ImportanceMeter score={article.importance_score} />
        <span>·</span>
        <span>{article.source_name}</span>
        <span>·</span>
        {article.tags.slice(0, 3).map((tag) => (
          <span key={tag} className="news-card__tag">
            {tag}
          </span>
        ))}
        <Link className="link-button" style={{ marginLeft: "auto" }} to={`/article/${article.id}`}>
          站内解读 →
        </Link>
      </div>
    </article>
  );
}
