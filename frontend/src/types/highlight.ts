/** 首页「近一个月最热」板块类型：与后端 /api/highlights/monthly 响应一致 */

export interface MonthlyHighlightArticle {
  rank: number;
  news_id: string;
  title: string;
  /** 有翻译缓存时才有值；空串则退回英文标题 */
  title_zh: string;
  company_label: string;
  company_key: string;
  category_label: string;
  source_name: string;
  source_kind_label: string;
  importance_score: number;
  published_at: string;
  reason: string;
}

export interface MonthlyHighlightRepo {
  rank: number;
  full_name: string;
  stars: number;
  gained: number;
  appearances: number;
  /** star_gain = 月度 Star 增量；board_appearance = 上榜天数兜底口径 */
  basis: "star_gain" | "board_appearance" | string;
  language: string;
  description: string;
  html_url: string;
}

export interface MonthlyHighlightCount {
  key: string;
  label: string;
  count: number;
}

export interface MonthlyHighlights {
  window_days: number;
  generated_at: string;
  total_articles: number;
  articles: MonthlyHighlightArticle[];
  repositories: MonthlyHighlightRepo[];
  top_companies: MonthlyHighlightCount[];
  top_categories: MonthlyHighlightCount[];
  summary: string;
  repo_note: string;
}
