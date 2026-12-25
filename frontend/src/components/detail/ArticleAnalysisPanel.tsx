/** 左侧「本站解析」上半部分：标题、中文摘要、音视频说明 + 正文译文阅读器
 *
 * 分工（v0.5 起）：
 * - 「AI 解读」单独抽成整页最宽的 ArticleInsightPanel，不再挤在左栏；
 * - 正文译文交给 ContentTranslationReader，按段渲染、滚动续翻；
 * - 这里只保留身份信息（机构/分类/来源）、摘要与音视频说明。
 *
 * 三条诚实原则保持不变：机器翻译标机器翻译、没抓到正文说明原因、没有模型就不写「AI 解读」。
 */

import { CompanyBadge } from "../common/CompanyBadge";
import { ImportanceMeter } from "../common/ImportanceMeter";
import { CATEGORY_FALLBACK_META, SOURCE_KIND_LABELS } from "../../lib/labels";
import { formatDateTime } from "../../lib/formatters";
import { useCatalogContext } from "../../context/CatalogContext";
import type { NewsDetailPageData } from "../../types/newsDetail";
import { ContentTranslationReader } from "./ContentTranslationReader";

const TRANSLATION_SOURCE_LABELS: Record<string, string> = {
  llm: "模型翻译",
  machine: "机器翻译",
  none: "未翻译",
};

export function ArticleAnalysisPanel({ detail }: { detail: NewsDetailPageData }) {
  const { article, translation, content, content_translation: contentTranslation, insight, media } = detail;
  const { catalog } = useCatalogContext();
  const categoryMeta =
    catalog?.categories.find((option) => option.key === article.category) ??
    CATEGORY_FALLBACK_META[article.category];

  const hasTranslation = Boolean(translation.title_zh);
  const displayTitle = translation.title_zh || article.title;

  const summaryText = translation.summary_zh || article.ai_summary || article.raw_snippet;
  const summaryIsAi = Boolean(translation.summary_zh) || article.summary_mode === "llm";
  const summaryLabel = translation.summary_zh
    ? "中文摘要（译文）"
    : article.summary_mode === "llm"
      ? "AI 摘要"
      : "原文摘录";

  const isLlmInsight = insight.mode === "llm";
  const isMedia = media.kind === "video" || media.kind === "podcast";

  return (
    <div className="analysis">
      <div className="analysis__badges">
        <CompanyBadge label={article.company_label} color={article.company_color} />
        <span className="badge" style={{ background: `${categoryMeta.color}1a`, color: categoryMeta.color }}>
          {categoryMeta.label}
        </span>
        <span className="badge badge--outline">{SOURCE_KIND_LABELS[article.source_kind]}</span>
        <span className={hasTranslation ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
          {TRANSLATION_SOURCE_LABELS[translation.source] ?? translation.source}
        </span>
        <span className={isLlmInsight ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
          {isLlmInsight ? "模型解读" : "规则速览"}
        </span>
        {article.tags.slice(0, 3).map((tag) => (
          <span key={tag} className="news-card__tag">
            {tag}
          </span>
        ))}
      </div>

      <h2 className="analysis__title">{displayTitle}</h2>
      {hasTranslation ? <p className="analysis__original-title">{article.title}</p> : null}

      <p className="analysis__meta">
        {article.source_name} · {formatDateTime(article.published_at)} · <ImportanceMeter score={article.importance_score} />
      </p>

      {translation.note ? <p className="analysis__note">{translation.note}</p> : null}

      {summaryText ? (
        <section className="analysis__block">
          <h3 className="analysis__block-title">
            {summaryLabel}
            {summaryIsAi ? null : <span className="analysis__block-tag">原文引用，非 AI 摘要</span>}
          </h3>
          <p className="analysis__paragraph">{summaryText}</p>
        </section>
      ) : null}

      <ContentTranslationReader
        articleId={article.id}
        content={content}
        contentTranslation={contentTranslation}
        chunks={content.chunks ?? []}
      />

      {isMedia ? (
        <section className="analysis__block">
          <h3 className="analysis__block-title">
            {media.kind === "podcast" ? "播客内容说明" : "视频内容说明"}
            <span className="analysis__block-tag">{media.provider || "未知平台"}</span>
          </h3>
          <p className="analysis__paragraph">
            {article.ai_summary || translation.summary_zh || article.raw_snippet || "该音视频条目暂无节目简介。"}
          </p>
          {media.transcript_note ? <p className="analysis__note">{media.transcript_note}</p> : null}
          {!media.transcript_supported ? (
            <p className="analysis__note">
              当前没有可用的逐字稿通道，所以这里不提供「对话翻译」—— 只有节目简介的中文译文，右侧可直接播放原节目。
            </p>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
