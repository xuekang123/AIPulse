/** 站内文章详情页：最上方是可折叠的 AI 解读，下面是「左译文 / 右原站」等高分栏
 *
 * 全站所有新闻外链都指向 /article/:id，用户不再被直接甩出站外；原站链接仍保留在页面内。
 * 解读板块单独占满整行，是因为它是本页的核心价值，挤在窄栏里读不出「为什么重要」；
 * 但默认只露一段摘要（`.insight-hero--collapsed`），点箭头才铺开，避免一进页面就把译文挤没。
 * 分栏用 fill 模式：两列等高、各自内部滚动，页面本身不再整体往下滚。
 */

import { useCallback, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchNewsDetailPage } from "../api/newsDetailApi";
import { ErrorState } from "../components/common/ErrorState";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ArticleAnalysisPanel } from "../components/detail/ArticleAnalysisPanel";
import { ArticleInsightPanel } from "../components/detail/ArticleInsightPanel";
import { DetailSplitLayout } from "../components/detail/DetailSplitLayout";
import { OriginalEmbedPanel } from "../components/detail/OriginalEmbedPanel";
import { TopBar } from "../components/layout/TopBar";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { formatDateTime } from "../lib/formatters";
import type { NewsDetailPageData } from "../types/newsDetail";

export function ArticleDetailPage() {
  const { articleId = "" } = useParams();
  const loader = useCallback(() => fetchNewsDetailPage(articleId), [articleId]);
  const { data, loading, error, reload, setData } = useAsyncResource<NewsDetailPageData>(loader, [articleId]);
  const [reanalyzing, setReanalyzing] = useState(false);
  // 解读默认收起（只露摘要），展开后页面要给下方分栏让出高度，所以状态提到页面这一层
  const [insightOpen, setInsightOpen] = useState(false);

  const reanalyze = useCallback(async () => {
    // refresh=true 绕过缓存：重抓正文、重翻、重算解读（配了模型后用它升级质量）
    setReanalyzing(true);
    try {
      const fresh = await fetchNewsDetailPage(articleId, true);
      setData(fresh);
    } finally {
      setReanalyzing(false);
    }
  }, [articleId, setData]);

  return (
    <>
      <TopBar
        title="文章详情"
        subtitle="上方解读可折叠，左下译文、右下原站各自在窗口内滚动"
        actions={
          <>
            <Link className="button button--ghost" to="/news">
              ← 返回 AI 动态
            </Link>
            {data ? (
              <button type="button" className="button" onClick={() => void reanalyze()} disabled={reanalyzing}>
                {reanalyzing ? "重新解析中 …" : "重新解析"}
              </button>
            ) : null}
          </>
        }
      />

      <main className={`page page--fill ${insightOpen ? "page--fill--insight-open" : ""}`.trim()}>
        {loading && !data ? <LoadingSkeleton rows={3} height={140} /> : null}
        {error ? <ErrorState message={error} onRetry={reload} /> : null}

        {data ? (
          <>
            <ArticleInsightPanel
              insight={data.insight}
              expanded={insightOpen}
              onToggle={() => setInsightOpen((value) => !value)}
              onReanalyze={reanalyze}
              reanalyzing={reanalyzing}
            />

            <DetailSplitLayout
              fill
              analysis={
                <section className="card detail-card" data-scroll-root="">
                  <ArticleAnalysisPanel detail={data} />
                </section>
              }
              source={
                <OriginalEmbedPanel
                  url={data.content.original_url || data.article.url}
                  embedUrl={data.media.embed_url}
                  canEmbed={data.media.can_embed}
                  kind={data.media.kind}
                  provider={data.media.provider}
                  note={data.media.note}
                />
              }
            />
            <p className="pill-note">
              本条解析生成于 {formatDateTime(data.generated_at)} · 译文来源 {data.translation.model || data.translation.source} ·
              解读模式 {data.insight.model || data.insight.mode}
            </p>
          </>
        ) : null}
      </main>
    </>
  );
}
