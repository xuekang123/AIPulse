/** 新闻相关类型：与后端 /api/news 响应一一对应 */

export type SourceKind =
  | "official_blog"
  | "news_media"
  | "interview"
  | "research"
  | "community"
  | "social"
  | "github";

export type NewsCategory =
  | "model_release"
  | "product_launch"
  | "research_paper"
  | "funding_business"
  | "policy_safety"
  | "people_interview"
  | "infrastructure"
  | "open_source"
  | "industry_view";

/** 摘要真实来源：llm = 模型生成的中文摘要；excerpt = 原文摘录（未启用模型时） */
export type SummaryMode = "llm" | "excerpt";

export interface NewsArticle {
  id: string;
  title: string;
  url: string;
  source_name: string;
  source_kind: SourceKind;
  company_key: string;
  company_label: string;
  company_color: string;
  company_region: string;
  category: NewsCategory;
  published_at: string;
  /** 原文摘录：仅作引用，永远不是「AI 摘要」 */
  raw_snippet: string;
  /** 模型生成的摘要：未启用模型时为空字符串，前端必须据此降级展示 */
  ai_summary: string;
  summary_mode: SummaryMode;
  importance_score: number;
  tags: string[];
  language: string;
  is_stale_snapshot: boolean;
}

export interface NewsListResponse {
  /** 满足筛选条件的总条数，用于「已加载 N / 共 M 条」与加载更多 */
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
  items: NewsArticle[];
}

/** 后端 /api/news/defaults 下发的默认口径，避免前后端各写一套魔法数 */
export interface NewsDefaults {
  /** 0 = 跟随日报的分渠道窗口（新闻 24h / 官方 72h / 访谈 168h） */
  default_lookback_hours: number;
  news_lookback_hours: number;
  official_lookback_hours: number;
  interview_lookback_hours: number;
  page_size: number;
}

export interface NewsQueryParams {
  company?: string;
  category?: NewsCategory | "";
  sourceKind?: SourceKind | "";
  keyword?: string;
  lookbackHours?: number;
  limit?: number;
  offset?: number;
}
