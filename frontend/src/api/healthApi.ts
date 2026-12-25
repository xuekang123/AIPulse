/** 健康检查接口：数据源状态页用它展示后端运行信息 */

import { requestJson } from "./httpClient";

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  server_time: string;
  /** 只给文件名，不暴露服务器绝对路径 */
  database_file: string;
  news_total: number;
  llm_ready: boolean;
  llm_provider: string;
  llm_model: string;
  llm_note: string;
  google_news_enabled: boolean;
  google_news_reachable: boolean;
  google_news_note: string;
  scheduler_enabled: boolean;
  refresh_running: boolean;
  latest_digest_date: string | null;
  latest_digest_generated_at: string | null;
  news_window_hours: number;
  interview_window_hours: number;
  official_window_hours?: number;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health");
}
