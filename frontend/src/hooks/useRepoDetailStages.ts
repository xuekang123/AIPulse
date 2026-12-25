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
  /** 当前展示的 README 文档路径（空 = 主 README） */
  readmePath: string;
  /** 是否处在从 README 点进来的子文档里（决定卡片是否显示「返回 README」） */
  inReadmeSubDoc: boolean;
  refreshAll: () => Promise<void>;
  retryReadme: () => Promise<void>;
  retryIssues: () => Promise<void>;
  regenerateInsight: () => Promise<void>;
  /** README 里的同仓库文档：在当前卡片里换文档，不新开窗口 */
  openReadmeDoc: (path: string) => Promise<void>;
  /** 回到上一层 README（主 README 或上一个文档） */
  backReadme: () => Promise<void>;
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
  /** README 里点进来的子文档：当前路径 + 返回栈 */
  const [readmePath, setReadmePath] = useState("");
  const [readmeStack, setReadmeStack] = useState<string[]>([]);
  /** 已看过的文档放内存：来回切中英文 README 不该每次都重新请求 */
  const readmeDocsRef = useRef(new Map<string, RepoReadme>());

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
    async (session: number, refresh: boolean, path = "") => {
      patchLoading({ readme: true });
      try {
        const data = await fetchRepoReadme(owner, repo, refresh, path);
        if (sessionRef.current !== session) return null;
        readmeDocsRef.current.set(path, data);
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
      // 整页刷新一律回到主 README，并把子文档缓存作废（否则刷完还看着旧文档）
      setReadmePath("");
      setReadmeStack([]);
      readmeDocsRef.current.clear();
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
    // 重试的是「当前正在看的那份文档」，不是永远重抓主 README
    await loadReadme(session, true, readmePath);
  }, [loadReadme, readmePath]);

  const retryIssues = useCallback(async () => {
    const session = sessionRef.current;
    await loadIssues(session, true);
  }, [loadIssues]);

  const regenerateInsight = useCallback(async () => {
    await loadInsight(sessionRef.current, true);
  }, [loadInsight]);

  /** 统一切换 README 文档：命中内存缓存就立刻换，否则在卡片内加载 */
  const switchReadmeDoc = useCallback(
    async (target: string, nextStack: string[]) => {
      const session = sessionRef.current;
      setReadmePath(target);
      setReadmeStack(nextStack);
      const cached = readmeDocsRef.current.get(target);
      if (cached) {
        setReadme(cached);
        patchError("readme", null);
        return;
      }
      await loadReadme(session, false, target);
    },
    [loadReadme, patchError],
  );

  const openReadmeDoc = useCallback(
    async (path: string) => {
      if (!path || path === readmePath) return;
      await switchReadmeDoc(path, [...readmeStack, readmePath]);
    },
    [readmePath, readmeStack, switchReadmeDoc],
  );

  const backReadme = useCallback(async () => {
    if (readmeStack.length === 0) return;
    const next = readmeStack[readmeStack.length - 1];
    await switchReadmeDoc(next, readmeStack.slice(0, -1));
  }, [readmeStack, switchReadmeDoc]);

  return {
    overview,
    readme,
    issues,
    insight,
    loading,
    error,
    stageErrors,
    readmePath,
    inReadmeSubDoc: readmePath !== "",
    refreshAll,
    retryReadme,
    retryIssues,
    regenerateInsight,
    openReadmeDoc,
    backReadme,
  };
}
