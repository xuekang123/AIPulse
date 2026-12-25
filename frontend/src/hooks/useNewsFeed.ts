/** 新闻列表 Hook：支持「加载更多」分页，切换筛选时重置已加载页数 */

import { useCallback, useEffect, useRef, useState } from "react";

import { fetchNewsList } from "../api/newsApi";
import type { NewsArticle, NewsListResponse, NewsQueryParams } from "../types/news";

export interface NewsFeedState {
  items: NewsArticle[];
  total: number;
  hasMore: boolean;
  loading: boolean;
  loadingMore: boolean;
  error: string | null;
  loadedCount: number;
  loadMore: () => void;
  reload: () => void;
}

const DEFAULT_PAGE_SIZE = 40;

export function useNewsFeed(params: NewsQueryParams): NewsFeedState {
  const { company, category, sourceKind, keyword, lookbackHours } = params;
  const pageSize = params.limit ?? DEFAULT_PAGE_SIZE;

  const [items, setItems] = useState<NewsArticle[]>([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);
  // 防止「加载更多」被连点触发多次同类请求
  const inFlight = useRef(false);

  const loadPage = useCallback(
    (offset: number, append: boolean) => {
      if (inFlight.current) return;
      inFlight.current = true;
      if (append) setLoadingMore(true);
      else {
        setLoading(true);
        setError(null);
      }
      fetchNewsList({ ...params, limit: pageSize, offset })
        .then((response: NewsListResponse) => {
          setTotal(response.total);
          setHasMore(response.has_more);
          setItems((previous) => {
            if (!append) return response.items;
            const seen = new Set(previous.map((article) => article.id));
            return [...previous, ...response.items.filter((article) => !seen.has(article.id))];
          });
        })
        .catch((cause: unknown) => {
          setError(cause instanceof Error ? cause.message : "加载失败，请稍后重试");
        })
        .finally(() => {
          inFlight.current = false;
          setLoading(false);
          setLoadingMore(false);
        });
    },
    // params 每次渲染都是新对象，按字段逐个声明依赖
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [company, category, sourceKind, keyword, lookbackHours, pageSize],
  );

  useEffect(() => {
    loadPage(0, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company, category, sourceKind, keyword, lookbackHours, pageSize, reloadToken]);

  const loadMore = useCallback(() => {
    if (loading || loadingMore || !hasMore) return;
    loadPage(items.length, true);
  }, [hasMore, items.length, loadPage, loading, loadingMore]);

  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  return {
    items,
    total,
    hasMore,
    loading,
    loadingMore,
    error,
    loadedCount: items.length,
    loadMore,
    reload,
  };
}
