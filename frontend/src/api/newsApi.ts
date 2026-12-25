/** 新闻接口调用 */

import type { NewsArticle, NewsDefaults, NewsListResponse, NewsQueryParams } from "../types/news";
import { buildQueryString, requestJson } from "./httpClient";

export function fetchNewsList(params: NewsQueryParams = {}): Promise<NewsListResponse> {
  const query = buildQueryString({
    company: params.company,
    category: params.category,
    source_kind: params.sourceKind,
    keyword: params.keyword,
    // 0 表示「跟随日报口径」：不传参数，由后端按渠道窗口过滤
    lookback_hours: params.lookbackHours || undefined,
    limit: params.limit ?? 40,
    offset: params.offset ?? 0,
  });
  return requestJson<NewsListResponse>(`/news${query}`);
}

/** 默认时间窗与分页大小由后端下发，前端不再硬编码 168 / 150 这类魔法数 */
export function fetchNewsDefaults(): Promise<NewsDefaults> {
  return requestJson<NewsDefaults>("/news/defaults");
}

export function fetchNewsDetail(articleId: string): Promise<NewsArticle> {
  return requestJson<NewsArticle>(`/news/${articleId}`);
}
