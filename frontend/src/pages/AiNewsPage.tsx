/** AI 动态页：按公司 / 分类 / 渠道 / 时间窗 / 关键词检索全部采集到的新闻，并支持分页加载 */

import { useCallback, useEffect, useState } from "react";
import { TopBar } from "../components/layout/TopBar";
import { NewsFilterBar, type NewsFilterState } from "../components/news/NewsFilterBar";
import { NewsFeedList } from "../components/news/NewsFeedList";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ErrorState } from "../components/common/ErrorState";
import { EmptyState } from "../components/common/EmptyState";
import { useNewsFeed } from "../hooks/useNewsFeed";
import { useHealthStatus } from "../hooks/useHealthStatus";
import { fetchNewsDefaults } from "../api/newsApi";
import type { NewsCategory, SourceKind } from "../types/news";

/** 时间窗默认值：0 表示跟随日报口径；仅在请求失败时用这套兜底 */
const FALLBACK_DEFAULTS = { lookbackHours: 0, pageSize: 40 };

export function AiNewsPage() {
  const [filters, setFilters] = useState<NewsFilterState>({
    company: "",
    category: "",
    sourceKind: "",
    keyword: "",
    lookbackHours: FALLBACK_DEFAULTS.lookbackHours,
  });
  const [pageSize, setPageSize] = useState(FALLBACK_DEFAULTS.pageSize);
  const { data: health } = useHealthStatus();

  // 时间窗与分页大小以后端为准，避免前端写死 168 小时这种和后端不一致的魔法数
  useEffect(() => {
    let cancelled = false;
    fetchNewsDefaults()
      .then((defaults) => {
        if (cancelled) return;
        setFilters((previous) => ({ ...previous, lookbackHours: defaults.default_lookback_hours }));
        setPageSize(defaults.page_size);
      })
      .catch(() => {
        /* 兜底值已就位，无需提示 */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleFilterChange = useCallback((patch: Partial<NewsFilterState>) => {
    setFilters((previous) => ({ ...previous, ...patch }));
  }, []);

  const handleReset = useCallback(
    () => setFilters((previous) => ({ ...previous, company: "", category: "", sourceKind: "", keyword: "" })),
    [],
  );

  const { items, total, hasMore, loading, loadingMore, error, loadMore, reload } = useNewsFeed({
    company: filters.company || undefined,
    category: (filters.category || "") as NewsCategory | "",
    sourceKind: (filters.sourceKind || "") as SourceKind | "",
    keyword: filters.keyword || undefined,
    lookbackHours: filters.lookbackHours,
    limit: pageSize,
  });

  const summaryIsExcerptOnly = health ? health.llm_ready === false : false;

  return (
    <>
      <TopBar
        title="AI 动态"
        subtitle="官方一手、科技媒体、人物访谈、技术社区四类渠道汇总，全部保留原文链接"
        actions={
          <button type="button" className="button button--ghost" onClick={reload} disabled={loading}>
            {loading ? "加载中 …" : "重新加载"}
          </button>
        }
      />

      <main className="page">
        <NewsFilterBar
          value={filters}
          onChange={handleFilterChange}
          onReset={handleReset}
          total={total}
          loadedCount={items.length}
        />

        {summaryIsExcerptOnly ? (
          <p className="pill-note" style={{ marginBottom: 16 }}>
            当前未配置摘要模型，条目下方展示的是<strong>原文摘录</strong>而非 AI 摘要。
            在 <code>backend/.env</code> 配好 <code>AI_PULSE_LLM_API_KEY</code>（或本机跑 Ollama）后重启即可自动切换为中文摘要。
          </p>
        ) : null}

        {loading && items.length === 0 ? <LoadingSkeleton rows={4} height={120} /> : null}

        {error ? <ErrorState message={error} onRetry={reload} /> : null}

        {!loading && !error && items.length === 0 ? (
          <EmptyState
            title="没有匹配的动态"
            description="试试放宽时间范围、清空关键词，或先到「数据源状态」确认采集是否正常。"
          />
        ) : null}

        {items.length > 0 ? <NewsFeedList articles={items} /> : null}

        {items.length > 0 ? (
          <div className="feed-pager">
            <span className="section-header__hint">
              已加载 {items.length} / 共 {total} 条
            </span>
            {hasMore ? (
              <button type="button" className="button button--ghost" onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? "加载中 …" : "加载更多"}
              </button>
            ) : (
              <span className="section-header__hint">已到底部</span>
            )}
          </div>
        ) : null}
      </main>
    </>
  );
}
