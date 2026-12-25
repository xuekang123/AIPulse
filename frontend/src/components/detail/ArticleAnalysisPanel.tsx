/** 左侧「本站解析」：标题、徽标、摘要 + 正文译文阅读器，每块都能独立加载
 *
 * 分工（v0.5 起）：
 * - 「AI 解读」单独抽成整页最宽的 ArticleInsightPanel，不再挤在左栏；
 * - 正文译文交给 ContentTranslationReader，按段渲染、滚动续翻；
 * - 这里只保留身份信息（机构/分类/来源）、摘要与音视频说明。
 *
 * v0.9 起接收分阶段数据：标题与徽标来自 overview（最先到），
 * 中文标题/摘要等 translation，正文译文等 content —— 谁到了渲染谁，
 * 未到的模块只在自己位置显示骨架，不再「整页等一个响应」。
 *
 * 三条诚实原则保持不变：机器翻译标机器翻译、没抓到正文说明原因、没有模型就不写「AI 解读」。
 */

import { CompanyBadge } from "../common/CompanyBadge";
import { ImportanceMeter } from "../common/ImportanceMeter";
import { ModuleLoadingPlaceholder } from "../common/ModuleLoadingPlaceholder";
import { CATEGORY_FALLBACK_META, SOURCE_KIND_LABELS } from "../../lib/labels";
import { formatDateTime } from "../../lib/formatters";
import { useCatalogContext } from "../../context/CatalogContext";
import type { NewsArticle } from "../../types/news";
import type {
  ArticleContent,
  ArticleTranslation,
  ContentTranslation,
  MediaKind,
} from "../../types/newsDetail";
import { ContentTranslationReader } from "./ContentTranslationReader";

const TRANSLATION_SOURCE_LABELS: Record<string, string> = {
  llm: "模型翻译",
  machine: "机器翻译",
  none: "未翻译",
};

interface ArticleAnalysisPanelProps {
  article: NewsArticle;
  /** 媒体类型来自 overview/source 阶段：video / podcast 才多显示一段音视频说明 */
  mediaKind: MediaKind;
  /** 音视频能力说明（逐字稿是否可用等），由 source 阶段补全 */
  mediaNote?: string;
  translation: ArticleTranslation | null;
  translationLoading: boolean;
  translationError: string | null;
  content: ArticleContent | null;
  contentTranslation: ContentTranslation | null;
  contentLoading: boolean;
  contentError: string | null;
  onRetryContent: () => void;
  /** 解读模式只用来打「模型解读 / 规则速览」这个徽标，没到就不打 */
  insightMode: "llm" | "rule" | null;
}

export function ArticleAnalysisPanel({
  article,
  mediaKind,
  mediaNote,
  translation,
  translationLoading,
  translationError,
  content,
  contentTranslation,
  contentLoading,
  contentError,
  onRetryContent,
  insightMode,
}: ArticleAnalysisPanelProps) {
  const { catalog } = useCatalogContext();
  const categoryMeta =
    catalog?.categories.find((option) => option.key === article.category) ??
    CATEGORY_FALLBACK_META[article.category];

  const hasTranslation = Boolean(translation?.title_zh);
  const displayTitle = translation?.title_zh || article.title;

  const summaryText = translation?.summary_zh || article.ai_summary || article.raw_snippet;
  const summaryIsAi = Boolean(translation?.summary_zh) || article.summary_mode === "llm";
  const summaryLabel = translation?.summary_zh
    ? "中文摘要（译文）"
    : article.summary_mode === "llm"
      ? "AI 摘要"
      : "原文摘录";

  const isMedia = mediaKind === "video" || mediaKind === "podcast";
  const translationBadge = translation
    ? TRANSLATION_SOURCE_LABELS[translation.source] ?? translation.source
    : translationLoading
      ? "翻译中 …"
      : "未翻译";

  return (
    <div className="analysis">
      <div className="analysis__badges">
        <CompanyBadge label={article.company_label} color={article.company_color} />
        <span className="badge" style={{ background: `${categoryMeta.color}1a`, color: categoryMeta.color }}>
          {categoryMeta.label}
        </span>
        <span className="badge badge--outline">{SOURCE_KIND_LABELS[article.source_kind]}</span>
        <span className={hasTranslation ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
          {translationBadge}
        </span>
        {insightMode ? (
          <span className={insightMode === "llm" ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
            {insightMode === "llm" ? "模型解读" : "规则速览"}
          </span>
        ) : null}
        {article.tags.slice(0, 3).map((tag) => (
          <span key={tag} className="news-card__tag">
            {tag}
          </span>
        ))}
      </div>

      <h2 className="analysis__title">{displayTitle}</h2>
      {hasTranslation ? <p className="analysis__original-title">{article.title}</p> : null}

      <p className="analysis__meta">
        {article.source_name} · {formatDateTime(article.published_at)} ·{" "}
        <ImportanceMeter score={article.importance_score} />
      </p>

      {translation?.note ? <p className="analysis__note">{translation.note}</p> : null}
      {translationError ? <p className="analysis__note">标题与摘要翻译没取到：{translationError}</p> : null}

      {summaryText ? (
        <section className="analysis__block">
          <h3 className="analysis__block-title">
            {summaryLabel}
            {summaryIsAi ? null : <span className="analysis__block-tag">原文引用，非 AI 摘要</span>}
          </h3>
          <p className="analysis__paragraph">{summaryText}</p>
        </section>
      ) : translationLoading ? (
        <ModuleLoadingPlaceholder label="正在翻译标题与摘要" rows={1} height={56} />
      ) : null}

      {content && contentTranslation ? (
        <ContentTranslationReader
          articleId={article.id}
          content={content}
          contentTranslation={contentTranslation}
          chunks={content.chunks ?? []}
        />
      ) : (
        <section className="analysis__block">
          <h3 className="analysis__block-title">
            正文译文
            <span className="analysis__block-tag">独立加载</span>
          </h3>
          {contentError ? (
            <ModuleLoadingPlaceholder
              label={`正文没取到：${contentError}`}
              rows={1}
              height={56}
              onRetry={onRetryContent}
            />
          ) : (
            <ModuleLoadingPlaceholder
              label={contentLoading ? "正在抓取原文正文并按段翻译首屏" : "正文排队中"}
              rows={3}
              height={76}
            />
          )}
        </section>
      )}

      {isMedia ? (
        <section className="analysis__block">
          <h3 className="analysis__block-title">
            {mediaKind === "podcast" ? "播客内容说明" : "视频内容说明"}
            <span className="analysis__block-tag">音视频</span>
          </h3>
          <p className="analysis__paragraph">
            {article.ai_summary || translation?.summary_zh || article.raw_snippet || "该音视频条目暂无节目简介。"}
          </p>
          {mediaNote ? <p className="analysis__note">{mediaNote}</p> : null}
          <p className="analysis__note">
            当前没有可用的逐字稿通道，所以这里不提供「对话翻译」—— 只有节目简介的中文译文，右侧可直接播放原节目。
          </p>
        </section>
      ) : null}
    </div>
  );
}
