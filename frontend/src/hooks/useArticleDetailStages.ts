/** 详情页分阶段加载编排：五个模块各取各的，谁先回来谁先渲染
 *
 * 依赖关系（决定了请求顺序，不是随意并发）：
 * - overview 无依赖，最先请求：标题、机构、摘要、原站入口立刻上屏；
 * - source / translation / content 三个互不依赖，拿到 overview 后同时发起：
 *   原站窗口、中文标题、正文译文分别就绪；
 * - insight 依赖正文与摘要，等 content 结束后再请求（后端解读要用正文做依据），
 *   这样不会重复抓页面、重复调翻译。
 *
 * refresh = true 时不清空旧数据，只把对应模块标成「更新中」，避免点「重新解析」
 * 整页回到骨架屏。
 */

import { useCallback, useEffect, useRef, useState } from "react";

import {
  fetchArticleContent,
  fetchArticleInsight,
  fetchArticleOverview,
  fetchArticleSource,
  fetchArticleTranslation,
} from "../api/newsDetailApi";
import type {
  ArticleContentStage,
  ArticleInsight,
  ArticleOverview,
  ArticleSource,
  ArticleTranslation,
} from "../types/newsDetail";

interface StageLoading {
  overview: boolean;
  source: boolean;
  translation: boolean;
  content: boolean;
  insight: boolean;
}

export interface ArticleDetailStages {
  overview: ArticleOverview | null;
  source: ArticleSource | null;
  translation: ArticleTranslation | null;
  content: ArticleContentStage | null;
  insight: ArticleInsight | null;
  loading: StageLoading;
  /** 首屏（overview）失败：整页只有这一处会拦断阅读 */
  error: string | null;
  /** 各模块自己的失败原因，展示在对应模块内，不影响其他模块 */
  stageErrors: Partial<Record<keyof StageLoading, string>>;
  refreshAll: () => Promise<void>;
  retryContent: () => Promise<void>;
  retryInsight: () => Promise<void>;
}

const EMPTY_LOADING: StageLoading = {
  overview: true,
  source: false,
  translation: false,
  content: false,
  insight: false,
};

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "请求失败";
}

export function useArticleDetailStages(articleId: string): ArticleDetailStages {
  const [overview, setOverview] = useState<ArticleOverview | null>(null);
  const [source, setSource] = useState<ArticleSource | null>(null);
  const [translation, setTranslation] = useState<ArticleTranslation | null>(null);
  const [content, setContent] = useState<ArticleContentStage | null>(null);
  const [insight, setInsight] = useState<ArticleInsight | null>(null);
  const [loading, setLoading] = useState<StageLoading>(EMPTY_LOADING);
  const [error, setError] = useState<string | null>(null);
  const [stageErrors, setStageErrors] = useState<Partial<Record<keyof StageLoading, string>>>({});

  /** 会话号：切换文章或重新加载时递增，晚回来的旧响应直接丢弃，避免串数据 */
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

  const loadSource = useCallback(
    async (session: number) => {
      patchLoading({ source: true });
      try {
        const data = await fetchArticleSource(articleId);
        if (sessionRef.current !== session) return;
        setSource(data);
        patchError("source", null);
      } catch (caught) {
        if (sessionRef.current !== session) return;
        patchError("source", messageOf(caught));
      } finally {
        if (sessionRef.current === session) patchLoading({ source: false });
      }
    },
    [articleId, patchError, patchLoading],
  );

  const loadTranslation = useCallback(
    async (session: number, refresh: boolean) => {
      patchLoading({ translation: true });
      try {
        const data = await fetchArticleTranslation(articleId, refresh);
        if (sessionRef.current !== session) return;
        setTranslation(data);
        patchError("translation", null);
      } catch (caught) {
        if (sessionRef.current !== session) return;
        patchError("translation", messageOf(caught));
      } finally {
        if (sessionRef.current === session) patchLoading({ translation: false });
      }
    },
    [articleId, patchError, patchLoading],
  );

  const loadContent = useCallback(
    async (session: number, refresh: boolean) => {
      patchLoading({ content: true });
      try {
        const data = await fetchArticleContent(articleId, refresh);
        if (sessionRef.current !== session) return null;
        setContent(data);
        patchError("content", null);
        return data;
      } catch (caught) {
        if (sessionRef.current !== session) return null;
        patchError("content", messageOf(caught));
        return null;
      } finally {
        if (sessionRef.current === session) patchLoading({ content: false });
      }
    },
    [articleId, patchError, patchLoading],
  );

  const loadInsight = useCallback(
    async (session: number, refresh: boolean) => {
      patchLoading({ insight: true });
      try {
        const data = await fetchArticleInsight(articleId, refresh);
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
    [articleId, patchError, patchLoading],
  );

  const loadAll = useCallback(
    async (refresh: boolean) => {
      const session = ++sessionRef.current;
      setError(null);
      if (!refresh) {
        setOverview(null);
        setSource(null);
        setTranslation(null);
        setContent(null);
        setInsight(null);
        setStageErrors({});
      }
      patchLoading({ overview: true });

      try {
        const data = await fetchArticleOverview(articleId);
        if (sessionRef.current !== session) return;
        setOverview(data);
      } catch (caught) {
        if (sessionRef.current === session) setError(messageOf(caught));
        patchLoading({ overview: false });
        return; // 连标题都拿不到，后面的阶段没有意义
      }
      if (sessionRef.current === session) patchLoading({ overview: false });

      // 三个互不依赖的模块并发跑：原站地址、中文标题、正文译文
      void loadSource(session);
      void loadTranslation(session, refresh);
      void loadContent(session, refresh).then(() => {
        // 解读要用正文做依据：正文这一批结束（成功或失败）后再请求
        if (sessionRef.current === session) void loadInsight(session, refresh);
      });
    },
    [articleId, loadContent, loadInsight, loadSource, loadTranslation, patchLoading],
  );

  useEffect(() => {
    void loadAll(false);
  }, [loadAll]);

  const refreshAll = useCallback(async () => {
    await loadAll(true);
  }, [loadAll]);

  const retryContent = useCallback(async () => {
    const session = sessionRef.current;
    const data = await loadContent(session, true);
    if (data && sessionRef.current === session) void loadInsight(session, true);
  }, [loadContent, loadInsight]);

  const retryInsight = useCallback(async () => {
    await loadInsight(sessionRef.current, true);
  }, [loadInsight]);

  return {
    overview,
    source,
    translation,
    content,
    insight,
    loading,
    error,
    stageErrors,
    refreshAll,
    retryContent,
    retryInsight,
  };
}
