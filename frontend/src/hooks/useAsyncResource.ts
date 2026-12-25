/** 通用异步资源 Hook：统一 loading / error / reload，页面不必重复写三态逻辑 */

import { useCallback, useEffect, useState } from "react";

export interface AsyncResource<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
  setData: (next: T | null) => void;
}

interface UseAsyncResourceOptions {
  /** 重新请求时是否保留上一次数据（切换筛选时避免列表闪烁） */
  keepPreviousData?: boolean;
  enabled?: boolean;
}

export function useAsyncResource<T>(
  loader: () => Promise<T>,
  deps: unknown[],
  options: UseAsyncResourceOptions = {},
): AsyncResource<T> {
  const { keepPreviousData = false, enabled = true } = options;
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    if (!keepPreviousData) {
      setData(null);
    }
    loader()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "加载失败，请稍后重试");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // deps 由调用方声明，这里只负责在依赖变化或手动 reload 时重新触发
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, reloadToken, enabled, keepPreviousData]);

  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  return { data, loading, error, reload, setData };
}
