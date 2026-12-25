/** 模型配置相关类型：与 backend/app/api/schemas/settings_schemas.py 一一对应 */

export type LlmProvider = "auto" | "openai" | "ollama" | "none";

export interface LlmSettings {
  provider: LlmProvider;
  base_url: string;
  model: string;
  ollama_base_url: string;
  has_api_key: boolean;
  /** 掩码，如 sk-…abcd；后端不会返回原文 */
  api_key_masked: string;
  api_key_source: "env" | "saved" | "none" | string;
  key_protection: string;
  storage_file: string;
  updated_at: string | null;
  llm_ready: boolean;
  llm_provider: string;
  llm_model: string;
  llm_note: string;
}

export interface LlmSettingsPatch {
  provider?: LlmProvider;
  base_url?: string;
  model?: string;
  /** 留空表示不修改已保存的 key */
  api_key?: string;
  clear_api_key?: boolean;
}

export interface LlmTestResult {
  ok: boolean;
  provider: string;
  model: string;
  latency_ms: number;
  sample: string;
  error: string;
}
