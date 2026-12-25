/** 日报与采集状态类型：与后端 /api/digest 响应一致 */

import type { GithubRepository } from "./github";
import type { NewsArticle, SummaryMode } from "./news";

export interface SourceStatus {
  source_name: string;
  source_kind: string;
  status: "ok" | "empty" | "failed" | "fallback";
  item_count: number;
  latency_ms: number;
  message: string;
}

export interface DigestStats {
  total_news: number;
  total_repositories: number;
  company_counts: Record<string, number>;
  category_counts: Record<string, number>;
  source_kinds: Record<string, number>;
  interview_count: number;
  fallback_item_count?: number;
}

/** 日报要点的溯源：index 对应 key_takeaways 下标；news 类型可直接跳站内详情页 */
export interface TakeawayRef {
  index: number;
  kind: "news" | "github";
  news_id: string;
  /** kind=github 时的 owner/repo，用于站内仓库详情页 */
  repo_full_name: string;
  label: string;
}

export interface DailyDigest {
  digest_date: string;
  generated_at: string;
  headline: string;
  overview: string;
  key_takeaways: string[];
  /** 与 key_takeaways 一一对应：这条为什么值得关注 */
  takeaway_reasons: string[];
  /** llm = 模型按重要性排过序；rule = 按重要度规则排序 */
  takeaway_rank_mode: "llm" | "rule";
  /** 规则模式下每条要点都对应一条具体新闻/统计；模型归纳的要点可能为空 */
  takeaway_refs: TakeawayRef[];
  news: NewsArticle[];
  github_daily: GithubRepository[];
  github_weekly: GithubRepository[];
  stats: DigestStats;
  source_statuses: SourceStatus[];
  agent_trace: string[];
  llm_model: string;
  /** 条目摘要的真实来源：llm = 模型生成；excerpt = 原文摘录 */
  summary_mode: SummaryMode;
  summary_llm_count: number;
  /** 各渠道实际使用的收录窗口，用于如实标注口径 */
  news_window_hours: number;
  interview_window_hours: number;
  official_window_hours: number;
  is_fresh: boolean;
}

export interface RefreshStatus {
  running: boolean;
  run_id: string | null;
  started_at: string | null;
  finished_at: string | null;
  last_error: string | null;
  last_digest_date: string | null;
}

/** 历史日报可选日期（后端 /api/digest/dates 只下发日期字符串） */
export interface DigestDateList {
  dates: string[];
}
