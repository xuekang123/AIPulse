/** 模型配置接口：读状态 / 保存 / 测试连接（key 只写不读，读回来永远是掩码） */

import { requestJson } from "./httpClient";
import type { LlmSettings, LlmSettingsPatch, LlmTestResult } from "../types/settings";

export function fetchLlmSettings(): Promise<LlmSettings> {
  return requestJson<LlmSettings>("/settings/llm");
}

export function saveLlmSettings(patch: LlmSettingsPatch): Promise<LlmSettings> {
  return requestJson<LlmSettings>("/settings/llm", {
    method: "PUT",
    body: JSON.stringify(patch),
  });
}

export function testLlmConnection(patch: LlmSettingsPatch): Promise<LlmTestResult> {
  return requestJson<LlmTestResult>("/settings/llm/test", {
    method: "POST",
    body: JSON.stringify(patch),
  });
}
