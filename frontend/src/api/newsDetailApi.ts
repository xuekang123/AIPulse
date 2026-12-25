/** 详情与翻译接口调用：详情页按阶段分模块取（v0.9），列表页走批量补译 */

import type {
  ArticleContentStage,
  ArticleInsight,
  ArticleOverview,
  ArticleSource,
  ArticleTranslation,
  ArticleTranslationBatch,
  ContentChunkBatch,
  NewsDetailPageData,
} from "../types/newsDetail";
import { requestJson } from "./httpClient";

/** 一次性聚合接口：仅「重新解析」兜底与旧链接兼容时用；页面正常加载走下面的分阶段接口 */
export function fetchNewsDetailPage(articleId: string, refresh = false): Promise<NewsDetailPageData> {
  const query = refresh ? "?refresh=true" : "";
  return requestJson<NewsDetailPageData>(`/news/${encodeURIComponent(articleId)}/detail${query}`);
}

/** 阶段一：身份信息 + 媒体类型，后端只读库，通常几十毫秒 */
export function fetchArticleOverview(articleId: string): Promise<ArticleOverview> {
  return requestJson<ArticleOverview>(`/news/${encodeURIComponent(articleId)}/overview`);
}

/** 阶段二：原文真实地址（解析聚合器中转链接，需要出网） */
export function fetchArticleSource(articleId: string): Promise<ArticleSource> {
  return requestJson<ArticleSource>(`/news/${encodeURIComponent(articleId)}/source`);
}

/** 阶段三：标题与摘要的中文翻译 */
export function fetchArticleTranslation(articleId: string, refresh = false): Promise<ArticleTranslation> {
  const query = refresh ? "?refresh=true" : "";
  return requestJson<ArticleTranslation>(`/news/${encodeURIComponent(articleId)}/translation${query}`);
}

/** 阶段四：正文抽取 + 首屏分块译文（最慢的一块，单独占位） */
export function fetchArticleContent(articleId: string, refresh = false): Promise<ArticleContentStage> {
  const query = refresh ? "?refresh=true" : "";
  return requestJson<ArticleContentStage>(`/news/${encodeURIComponent(articleId)}/content${query}`);
}

/** 阶段五：站内 AI 解读（依赖正文与摘要，前端在正文完成后才请求） */
export function fetchArticleInsight(articleId: string, refresh = false): Promise<ArticleInsight> {
  const query = refresh ? "?refresh=true" : "";
  return requestJson<ArticleInsight>(`/news/${encodeURIComponent(articleId)}/insight${query}`);
}

/** 列表页批量补译：后端每轮最多新翻 6 条，返回 pending 让调用方决定是否继续 */
export function fetchArticleTranslations(ids: string[]): Promise<ArticleTranslationBatch> {
  if (ids.length === 0) return Promise.resolve({ items: [], pending: 0 });
  return requestJson<ArticleTranslationBatch>("/news/translations", {
    method: "POST",
    body: JSON.stringify({ ids }),
  });
}

/** 正文分块翻译：给未翻译的块号，后端现翻并缓存（一次最多 4 块） */
export function fetchContentChunkTranslations(
  articleId: string,
  indices: number[],
): Promise<ContentChunkBatch> {
  if (indices.length === 0) return Promise.resolve({ chunk_size: 0, chunk_count: 0, items: [] });
  return requestJson<ContentChunkBatch>(
    `/news/${encodeURIComponent(articleId)}/content-translations`,
    {
      method: "POST",
      body: JSON.stringify({ indices }),
    },
  );
}
