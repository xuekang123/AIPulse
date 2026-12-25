/** 仓库详情页的分阶段加载编排：概览先出，README / Issue 并发，AI 解读最后
 *
 * 为什么是这个顺序：
 * - overview 只读本地日报（毫秒级），标题、涨星、语言、入口先上屏；
 * - README 与 Issue 互不依赖，拿到 overview 后同时发起；
 * - insight 后端要用 README 与 Issue 当依据，等这两块都结束（成功或失败）再请求，
 *   避免重复下载 README、重复消耗 GitHub 配额。
 *
 * refresh 时不清空旧数据，只把对应模块标成「更新中」，页面不会闪回骨架屏。
 */

import { useCallback, useEffect, useRef, useState } from "react";

import {
  fetchRepoInsight,
  fetchRepoIssues,
  fetchRepoOverview,
  fetchRepoReadme,
} from "../api/githubRepoDetailApi";
import type { RepoInsight, RepoIssues, RepoOverview, RepoReadme } from "../types/githubRepoDetail";

interface StageLoading {
  overview: boolean;
  readme: boolean;
  issues: boolean;
  insight: boolean;
}

export interface RepoDetailStages {
  overview: RepoOverview | null;
  readme: RepoReadme | null;
  issues: RepoIssues | null;
  insight: RepoInsight | null;
  loading: StageLoading;
  /** 概览失败：仓库不在榜单里等致命情况，整页只显示这一处错误 */
  error: string | null;
  stageErrors: Partial<Record<keyof StageLoading, string>>;
  refreshAll: () => Promise<void>;
  retryReadme: () => Promise<void>;
  retryIssues: () => Promise<void>;
  regenerateInsight: () => Promise<void>;
}

const EMPTY_LOADING: StageLoading = {
  overview: true,
  readme: false,
  issues: false,
  insight: false,
};

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "请求失败";
}

export function useRepoDetailStages(owner: string, repo: string): RepoDetailStages {
  const [overview, setOverview] = useState<RepoOverview | null>(null);
  const [readme, setReadme] = useState<RepoReadme | null>(null);
  const [issues, setIssues] = useState<RepoIssues | null>(null);
  const [insight, setInsight] = useState<RepoInsight | null>(null);
  const [loading, setLoading] = useState<StageLoading>(EMPTY_LOADING);
  const [error, setError] = useState<string | null>(null);
  const [stageErrors, setStageErrors] = useState<Partial<Record<keyof StageLoading, string>>>({});

  /** 会话号：切换仓库时递增，晚回来的旧响应直接丢弃，避免不同仓库的数据串在一起 */
  const sessionRef = useRef(0);

  const patchLoading = useCallback((patch: Partial<StageLoading>) => {
    setLoading((current) => ({ ...current, ...patch }));
  }, []);

  const patchError = useCallback((stage: keyof StageLoading, message: string | null) => {
    setStageErrors((current) => {
      const next = { ...current };
      if (message) next[stage] = message;
      else delete next[stage];
      return next;
    });
  }, []);

  const loadReadme = useCallback(
    async (session: number, refresh: boolean) => {
      patchLoading({ readme: true });
      try {
        const data = await fetchRepoReadme(owner, repo, refresh);
        if (sessionRef.current !== session) return null;
        setReadme(data);
        patchError("readme", null);
        return data;
      } catch (caught) {
        if (sessionRef.current !== session) return null;
        patchError("readme", messageOf(caught));
        return null;
      } finally {
        if (sessionRef.current === session) patchLoading({ readme: false });
      }
    },
    [owner, patchError, patchLoading, repo],
  );

  const loadIssues = useCallback(
    async (session: number, refresh: boolean) => {
      patchLoading({ issues: true });
      try {
        const data = await fetchRepoIssues(owner, repo, refresh);
        if (sessionRef.current !== session) return null;
        setIssues(data);
        patchError("issues", null);
        return data;
      } catch (caught) {
        if (sessionRef.current !== session) return null;
        patchError("issues", messageOf(caught));
        return null;
      } finally {
        if (sessionRef.current === session) patchLoading({ issues: false });
      }
    },
    [owner, patchError, patchLoading, repo],
  );

  const loadInsight = useCallback(
    async (session: number, refresh: boolean) => {
      patchLoading({ insight: true });
      try {
        const data = await fetchRepoInsight(owner, repo, refresh);
        if (sessionRef.current !== session) return;
        setInsight(data);
        patchError("insight", null);
      } catch (caught) {
        if (sessionRef.current !== session) return;
        patchError("insight", messageOf(caught));
      } finally {
        if (sessionRef.current === session) patchLoading({ insight: false });
      }
    },
    [owner, patchError, patchLoading, repo],
  );

  const loadAll = useCallback(
    async (refresh: boolean) => {
      const session = ++sessionRef.current;
      setError(null);
      if (!refresh) {
        setReadme(null);
        setIssues(null);
        setInsight(null);
        setStageErrors({});
      }
      patchLoading({ overview: true });

      try {
        const data = await fetchRepoOverview(owner, repo, refresh);
        if (sessionRef.current !== session) return;
        setOverview(data);
      } catch (caught) {
        if (sessionRef.current === session) setError(messageOf(caught));
        if (sessionRef.current === session) patchLoading({ overview: false });
        return; // 连仓库都不在榜单里，后面的模块没有意义
      }
      if (sessionRef.current === session) patchLoading({ overview: false });

      // README 与 Issue 并发；两块都结束后再请求解读（后端解读以它们为依据）
      const readmeTask = loadReadme(session, refresh);
      const issuesTask = loadIssues(session, refresh);
      void Promise.allSettled([readmeTask, issuesTask]).then(() => {
        if (sessionRef.current === session) void loadInsight(session, refresh);
      });
    },
    [loadInsight, loadIssues, loadReadme, owner, patchLoading, repo],
  );

  useEffect(() => {
    void loadAll(false);
  }, [loadAll]);

  const refreshAll = useCallback(async () => {
    await loadAll(true);
  }, [loadAll]);

  const retryReadme = useCallback(async () => {
    const session = sessionRef.current;
    await loadReadme(session, true);
  }, [loadReadme]);

  const retryIssues = useCallback(async () => {
    const session = sessionRef.current;
    await loadIssues(session, true);
  }, [loadIssues]);

  const regenerateInsight = useCallback(async () => {
    await loadInsight(sessionRef.current, true);
  }, [loadInsight]);

  return {
    overview,
    readme,
    issues,
    insight,
    loading,
    error,
    stageErrors,
    refreshAll,
    retryReadme,
    retryIssues,
    regenerateInsight,
  };
}
