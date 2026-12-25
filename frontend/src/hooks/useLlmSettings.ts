/** 模型配置的读写状态：负责拉取、保存、测试连接，并把结果回灌到界面 */

import { useCallback, useState } from "react";
import { fetchLlmSettings, saveLlmSettings, testLlmConnection } from "../api/settingsApi";
import { useAsyncResource } from "./useAsyncResource";
import type { LlmSettings, LlmSettingsPatch, LlmTestResult } from "../types/settings";

export interface LlmSettingsController {
  settings: LlmSettings | null;
  loading: boolean;
  error: string | null;
  saving: boolean;
  testing: boolean;
  saveError: string | null;
  testResult: LlmTestResult | null;
  save: (patch: LlmSettingsPatch) => Promise<boolean>;
  test: (patch: LlmSettingsPatch) => Promise<void>;
  reload: () => void;
  clearTestResult: () => void;
}

export function useLlmSettings(enabled: boolean): LlmSettingsController {
  const { data, loading, error, reload, setData } = useAsyncResource<LlmSettings>(fetchLlmSettings, [], {
    enabled,
  });
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<LlmTestResult | null>(null);

  const save = useCallback(
    async (patch: LlmSettingsPatch) => {
      setSaving(true);
      setSaveError(null);
      try {
        const next = await saveLlmSettings(patch);
        setData(next);
        return true;
      } catch (cause) {
        setSaveError(cause instanceof Error ? cause.message : "保存失败，请稍后重试");
        return false;
      } finally {
        setSaving(false);
      }
    },
    [setData],
  );

  const test = useCallback(async (patch: LlmSettingsPatch) => {
    setTesting(true);
    setTestResult(null);
    try {
      setTestResult(await testLlmConnection(patch));
    } catch (cause) {
      setTestResult({
        ok: false,
        provider: patch.provider ?? "",
        model: patch.model ?? "",
        latency_ms: 0,
        sample: "",
        error: cause instanceof Error ? cause.message : "测试失败",
      });
    } finally {
      setTesting(false);
    }
  }, []);

  const clearTestResult = useCallback(() => setTestResult(null), []);

  return {
    settings: data,
    loading,
    error,
    saving,
    testing,
    saveError,
    testResult,
    save,
    test,
    reload,
    clearTestResult,
  };
}
