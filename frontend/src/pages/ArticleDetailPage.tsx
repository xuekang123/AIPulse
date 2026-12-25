/** 站内文章详情页：最上方是可折叠的 AI 解读，下面是「左译文 / 右原站」等高分栏
 *
 * 全站所有新闻外链都指向 /article/:id，用户不再被直接甩出站外；原站链接仍保留在页面内。
 * 解读板块单独占满整行，是因为它是本页的核心价值，挤在窄栏里读不出「为什么重要」；
 * 但默认只露一段摘要（`.insight-hero--collapsed`），点箭头才铺开，避免一进页面就把译文挤没。
 *
 * v0.9 起改为「分模块加载」：身份信息 → 原站地址 / 中文标题 / 正文译文 三路并发 → 解读。
 * 哪个模块先回来就先渲染哪块，慢的模块只在自己位置上显示骨架，不再整页等一个聚合响应。
 * 分栏用 fill 模式：两列等高、各自内部滚动，页面本身不再整体往下滚。
 */

import { useCallback, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ErrorState } from "../components/common/ErrorState";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ModuleLoadingPlaceholder } from "../components/common/ModuleLoadingPlaceholder";
import { ArticleAnalysisPanel } from "../components/detail/ArticleAnalysisPanel";
import { ArticleInsightPanel } from "../components/detail/ArticleInsightPanel";
import { DetailSplitLayout } from "../components/detail/DetailSplitLayout";
import { OriginalEmbedPanel } from "../components/detail/OriginalEmbedPanel";
import { TopBar } from "../components/layout/TopBar";
import { useArticleDetailStages } from "../hooks/useArticleDetailStages";
import { formatDateTime } from "../lib/formatters";

export function ArticleDetailPage() {
  const { articleId = "" } = useParams();
  const stages = useArticleDetailStages(articleId);
  const { overview, source, translation, content, insight, loading, error, stageErrors } = stages;

  // 解读默认收起（只露摘要），展开后页面要给下方分栏让出高度，所以状态提到页面这一层
  const [insightOpen, setInsightOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const reanalyze = useCallback(async () => {
    // refresh=true 绕过缓存：重抓正文、重翻、重算解读（配了模型后用它升级质量）
    setRefreshing(true);
    try {
      await stages.refreshAll();
    } finally {
      setRefreshing(false);
    }
  }, [stages]);

  const anyStageLoading =
    loading.source || loading.translation || loading.content || loading.insight;

  const originalUrl = source?.url || overview?.article.url || "";
  const media = source?.media ?? overview?.media;

  return (
    <>
      <TopBar
        title="文章详情"
        subtitle="各模块独立加载：先到先显示，正文与解读在各自窗口内滚"
        actions={
          <>
            <Link className="button button--ghost" to="/news">
              ← 返回 AI 动态
            </Link>
            {overview ? (
              <button
                type="button"
                className="button"
                onClick={() => void reanalyze()}
                disabled={refreshing || anyStageLoading}
              >
                {refreshing ? "重新解析中 …" : "重新解析"}
              </button>
            ) : null}
          </>
        }
      />

      <main className={`page page--fill ${insightOpen ? "page--fill--insight-open" : ""}`.trim()}>
        {error ? <ErrorState message={error} onRetry={() => void stages.refreshAll()} /> : null}

        {/* 身份信息未到时：只给标题区骨架，别把整页做成转圈 */}
        {!overview && !error ? (
          <LoadingSkeleton rows={1} height={120} />
        ) : null}

        {overview ? (
          <>
            {insight ? (
              <ArticleInsightPanel
                insight={insight}
                expanded={insightOpen}
                onToggle={() => setInsightOpen((value) => !value)}
                onReanalyze={() => void stages.retryInsight()}
                reanalyzing={loading.insight}
              />
            ) : (
              <section className="insight-hero card insight-hero--collapsed">
                <header className="insight-hero__head">
                  <div>
                    <h2 className="insight-hero__title">AI 解读</h2>
                    <p className="insight-hero__subtitle">
                      {stageErrors.insight
                        ? `解读没取到：${stageErrors.insight}`
                        : loading.content
                          ? "等正文抓取完成后自动生成，先读下方的译文"
                          : "正在生成解读：概述、背景、影响与后续观察"}
                    </p>
                  </div>
                </header>
                <div className="insight-hero__body">
                  {stageErrors.insight ? (
                    <button type="button" className="button button--ghost" onClick={() => void stages.retryInsight()}>
                      重试这一块
                    </button>
                  ) : (
                    <ModuleLoadingPlaceholder label="解读生成中" rows={2} height={68} />
                  )}
                </div>
              </section>
            )}

            <DetailSplitLayout
              fill
              analysis={
                <section className="card detail-card" data-scroll-root="">
                  <ArticleAnalysisPanel
                    article={overview.article}
                    mediaKind={media?.kind ?? "web"}
                    mediaNote={media?.transcript_note || media?.note || undefined}
                    translation={translation}
                    translationLoading={loading.translation}
                    translationError={stageErrors.translation ?? null}
                    content={content?.content ?? null}
                    contentTranslation={content?.content_translation ?? null}
                    contentLoading={loading.content}
                    contentError={stageErrors.content ?? null}
                    onRetryContent={() => void stages.retryContent()}
                    insightMode={insight?.mode ?? null}
                  />
                </section>
              }
              source={
                source?.resolve_failed ? (
                  // 认得出是聚合器中转链接但没解析成功：绝不能把 Google 的跳转壳塞进 iframe（那是一张白纸）
                  <section className="embed-panel embed-panel--blocked">
                    <div className="embed-panel__head">
                      <div className="embed-panel__meta">
                        <span className="embed-panel__title">原文窗口</span>
                        <span className="embed-panel__host">news.google.com</span>
                      </div>
                      <div className="embed-panel__actions">
                        <a
                          className="button button--ghost button--sm"
                          href={originalUrl}
                          target="_blank"
                          rel="noreferrer noopener"
                        >
                          原站打开 ↗
                        </a>
                      </div>
                    </div>
                    <div className="embed-panel__blocked">
                      <p className="embed-panel__blocked-title">这条是聚合器跳转页，没能解析出发布方原文</p>
                      <p className="embed-panel__blocked-text">
                        入库时保存的是 Google News 的中转链接（<code>/rss/articles/…</code>），它本身没有正文。
                        这次解析发布方地址失败（Google 偶发限流，通常几分钟后自愈），所以不在这里内嵌一张白页。
                      </p>
                      <p className="embed-panel__blocked-text">
                        左侧译文来自抓取到的正文；要看原站，点下面按钮会在新标签页打开发布方页面（若仍未解析，会落到
                        Google 的跳转页）。
                      </p>
                      <a
                        className="button button--primary"
                        href={originalUrl}
                        target="_blank"
                        rel="noreferrer noopener"
                      >
                        在新标签页打开 ↗
                      </a>
                      <button type="button" className="button button--ghost button--sm" onClick={() => void stages.refreshAll()}>
                        再解析一次
                      </button>
                      <p className="embed-panel__blocked-path">{originalUrl}</p>
                    </div>
                  </section>
                ) : source ? (
                  <OriginalEmbedPanel
                    url={originalUrl}
                    embedUrl={media?.embed_url}
                    canEmbed={media?.can_embed}
                    kind={media?.kind}
                    provider={media?.provider}
                    note={media?.note}
                  />
                ) : (
                  <section className="embed-panel embed-panel--framed">
                    <div className="embed-panel__head">
                      <div className="embed-panel__meta">
                        <span className="embed-panel__title">原文窗口</span>
                        <span className="embed-panel__host">
                          {stageErrors.source ? "解析失败" : "正在解析原文地址 …"}
                        </span>
                      </div>
                      <div className="embed-panel__actions">
                        <a
                          className="button button--ghost button--sm"
                          href={originalUrl}
                          target="_blank"
                          rel="noreferrer noopener"
                        >
                          原站打开 ↗
                        </a>
                      </div>
                    </div>
                    <div className="embed-panel__frame-placeholder">
                      {stageErrors.source ? (
                        <p className="embed-panel__hint">{stageErrors.source}</p>
                      ) : (
                        <ModuleLoadingPlaceholder
                          label="正在解析发布方真实地址（聚合器链接会先换回原文站）"
                          rows={4}
                          height={72}
                        />
                      )}
                    </div>
                  </section>
                )
              }
            />

            <p className="pill-note">
              本条解析生成于 {formatDateTime(new Date().toISOString())} · 译文来源{" "}
              {translation?.model || translation?.source || "加载中"} · 解读模式{" "}
              {insight?.model || insight?.mode || "加载中"}
            </p>
          </>
        ) : null}
      </main>
    </>
  );
}
