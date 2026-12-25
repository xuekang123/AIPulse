/** 日报数据 Hook：加载最新或指定日期日报，并提供刷新触发 + 状态轮询 + 失败原因透出 */

import { useCallback, useEffect, useRef, useState } from "react";

import {
  fetchDigestByDate,
  fetchDigestDates,
  fetchLatestDigest,
  fetchRefreshStatus,
  triggerDigestRefresh,
} from "../api/digestApi";
import type { DailyDigest, RefreshStatus } from "../types/digest";
import { useAsyncResource } from "./useAsyncResource";

const POLL_INTERVAL_MS = 3000;

export function useDailyDigest(digestDate?: string) {
  const resource = useAsyncResource<DailyDigest>(
    () => (digestDate ? fetchDigestByDate(digestDate) : fetchLatestDigest()),
    [digestDate],
  );
  const [availableDates, setAvailableDates] = useState<string[]>([]);
  const [refreshStatus, setRefreshStatus] = useState<RefreshStatus | null>(null);
  const [refreshMessage, setRefreshMessage] = useState<string | null>(null);
  // 点击到后端返回之间有个空窗，用本地 submitting 顶住按钮，避免连点触发两次刷新
  const [submitting, setSubmitting] = useState(false);
  const pollTimer = useRef<number | null>(null);
  const { reload } = resource;

  const stopPolling = useCallback(() => {
    if (pollTimer.current !== null) {
      window.clearInterval(pollTimer.current);
      pollTimer.current = null;
    }
  }, []);

  useEffect(() => stopPolling, [stopPolling]);

  const loadDates = useCallback(() => {
    fetchDigestDates()
      .then((result) => setAvailableDates(result.dates ?? []))
      .catch(() => setAvailableDates([]));
  }, []);

  useEffect(() => {
    loadDates();
  }, [loadDates]);

  const startPolling = useCallback(() => {
    stopPolling();
    pollTimer.current = window.setInterval(async () => {
      try {
        const status = await fetchRefreshStatus();
        setRefreshStatus(status);
        if (!status.running) {
          stopPolling();
          // 抓取失败必须显式告诉用户，而不是静默停在旧数据上
          if (status.last_error) {
            setRefreshMessage(`刷新失败：${status.last_error}`);
          } else {
            setRefreshMessage("已刷新为最新数据");
          }
          reload();
          loadDates();
        }
      } catch (cause) {
        stopPolling();
        setRefreshMessage(cause instanceof Error ? `刷新状态查询失败：${cause.message}` : "刷新状态查询失败");
      }
    }, POLL_INTERVAL_MS);
  }, [loadDates, reload, stopPolling]);

  const refresh = useCallback(
    async (forceGithub = false) => {
      setSubmitting(true);
      setRefreshMessage("已提交刷新任务，正在抓取最新数据 …");
      try {
        const result = await triggerDigestRefresh(forceGithub);
        setRefreshMessage(result.message);
        startPolling();
      } catch (cause) {
        setRefreshMessage(cause instanceof Error ? `刷新失败：${cause.message}` : "刷新失败");
      } finally {
        setSubmitting(false);
      }
    },
    [startPolling],
  );

  return {
    digest: resource.data,
    loading: resource.loading,
    error: resource.error,
    reload,
    refresh,
    refreshMessage,
    refreshStatus,
    availableDates,
    isRefreshing: submitting || (refreshStatus?.running ?? false),
  };
}
