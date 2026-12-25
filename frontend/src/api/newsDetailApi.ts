/** 详情与翻译接口调用：详情页一次拿齐译文/正文/解读/内嵌能力，列表页走批量补译 */

import type {
  ArticleTranslationBatch,
  ContentChunkBatch,
  NewsDetailPageData,
} from "../types/newsDetail";
import { requestJson } from "./httpClient";

export function fetchNewsDetailPage(articleId: string, refresh = false): Promise<NewsDetailPageData> {
  const query = refresh ? "?refresh=true" : "";
  return requestJson<NewsDetailPageData>(`/news/${encodeURIComponent(articleId)}/detail${query}`);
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
