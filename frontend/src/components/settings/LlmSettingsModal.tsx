/** 模型配置弹窗：填 provider / base_url / model / API Key，可测试连接后保存。
 *
 * 安全约束（与后端一致，界面要明说）：
 * - key 只在提交时单向传给后端，接口永远只回掩码，所以输入框留空表示「不修改」；
 * - key 不写 localStorage / cookie，关掉页面即从内存消失；
 * - 落盘在后端 var 目录，Windows 下由 DPAPI 加密，换账户换机器都解不开。
 */

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useLlmSettings } from "../../hooks/useLlmSettings";
import type { LlmProvider, LlmSettingsPatch } from "../../types/settings";

interface LlmSettingsModalProps {
  open: boolean;
  onClose: () => void;
}

const PROVIDERS: Array<{ value: LlmProvider; label: string; hint: string }> = [
  { value: "auto", label: "自动判断", hint: "有 key 走远程，没有则探测本机 Ollama" },
  { value: "openai", label: "OpenAI 兼容", hint: "OpenAI / DeepSeek / 通义 / 自建网关都可" },
  { value: "ollama", label: "本地 Ollama", hint: "完全离线，默认 http://127.0.0.1:11434" },
  { value: "none", label: "关闭模型", hint: "只用原文摘录，不产生任何模型调用" },
];

export function LlmSettingsModal({ open, onClose }: LlmSettingsModalProps) {
  const { settings, loading, error, saving, testing, saveError, testResult, save, test, clearTestResult } =
    useLlmSettings(open);

  const [provider, setProvider] = useState<LlmProvider>("auto");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [keyVisible, setKeyVisible] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const firstFieldRef = useRef<HTMLInputElement | null>(null);

  // 打开时用后端状态初始化表单；key 输入框永远是空的（拿不到原文）
  useEffect(() => {
    if (!open || !settings) return;
    setProvider(settings.provider);
    setBaseUrl(settings.base_url);
    setModel(settings.model);
    setApiKey("");
    setKeyVisible(false);
    setNotice(null);
  }, [open, settings]);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => firstFieldRef.current?.focus(), 60);
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [open, onClose]);

  if (!open) return null;

  const buildPatch = (): LlmSettingsPatch => {
    const patch: LlmSettingsPatch = { provider, base_url: baseUrl.trim(), model: model.trim() };
    if (apiKey.trim()) patch.api_key = apiKey.trim();
    return patch;
  };

  const handleTest = () => {
    setNotice(null);
    void test(buildPatch());
  };

  const handleSave = async () => {
    setNotice(null);
    const ok = await save(buildPatch());
    if (ok) {
      setApiKey("");
      setNotice("已保存并立即生效，下一次抓取就会用新模型生成中文摘要。");
    }
  };

  const handleClearKey = async () => {
    const ok = await save({ clear_api_key: true });
    if (ok) {
      setApiKey("");
      setNotice("已清除保存的密钥。若 .env 里仍有 key，会继续沿用那一份。");
    }
  };

  const keyPlaceholder = settings?.has_api_key
    ? `已保存 ${settings.api_key_masked}，留空表示不修改`
    : "粘贴 API Key，例如 sk-…";

  return createPortal(
    <div className="modal" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal__panel" role="dialog" aria-modal="true" aria-labelledby="llm-settings-title">
        <header className="modal__head">
          <div>
            <h2 className="modal__title" id="llm-settings-title">
              模型配置
            </h2>
            <p className="modal__subtitle">配置后条目摘要与日报叙述改由模型生成；不配则如实展示「原文摘录」。</p>
          </div>
          <button type="button" className="modal__close" onClick={onClose} aria-label="关闭">
            ✕
          </button>
        </header>

        <div className="modal__body">
          <div className="settings-status">
            <span className={`dot dot--${settings?.llm_ready ? "ok" : "idle"}`} aria-hidden="true" />
            <span>
              当前状态：<strong>{settings?.llm_ready ? "模型可用" : "未启用模型"}</strong>
              {settings ? `（${settings.llm_model}）` : ""}
              {settings?.llm_note ? <span className="settings-status__note">{settings.llm_note}</span> : null}
            </span>
          </div>

          {loading ? <p className="modal__hint">正在读取当前配置 …</p> : null}
          {error ? <p className="modal__error">读取配置失败：{error}</p> : null}

          <fieldset className="settings-fieldset">
            <legend className="settings-fieldset__legend">提供方</legend>
            <div className="provider-grid">
              {PROVIDERS.map((item) => (
                <button
                  key={item.value}
                  type="button"
                  className={`provider-card${provider === item.value ? " provider-card--active" : ""}`}
                  onClick={() => {
                    setProvider(item.value);
                    clearTestResult();
                  }}
                  aria-pressed={provider === item.value}
                >
                  <span className="provider-card__label">{item.label}</span>
                  <span className="provider-card__hint">{item.hint}</span>
                </button>
              ))}
            </div>
          </fieldset>

          <div className="settings-grid">
            <label className="settings-field">
              <span className="settings-field__label">Base URL</span>
              <input
                ref={firstFieldRef}
                type="url"
                className="settings-input"
                value={baseUrl}
                onChange={(event) => setBaseUrl(event.target.value)}
                placeholder="https://api.openai.com/v1"
                autoComplete="off"
                spellCheck={false}
                disabled={provider === "none"}
              />
            </label>

            <label className="settings-field">
              <span className="settings-field__label">模型名</span>
              <input
                type="text"
                className="settings-input"
                value={model}
                onChange={(event) => setModel(event.target.value)}
                placeholder="gpt-4o-mini / deepseek-chat / qwen2.5:7b"
                autoComplete="off"
                spellCheck={false}
                disabled={provider === "none"}
              />
            </label>
          </div>

          <label className="settings-field">
            <span className="settings-field__label">
              API Key
              {settings?.has_api_key ? (
                <span className="settings-field__badge">已保存 {settings.api_key_masked}</span>
              ) : null}
            </span>
            <span className="settings-key">
              <input
                type={keyVisible ? "text" : "password"}
                className="settings-input"
                value={apiKey}
                onChange={(event) => setApiKey(event.target.value)}
                placeholder={keyPlaceholder}
                autoComplete="new-password"
                spellCheck={false}
                disabled={provider === "none" || provider === "ollama"}
              />
              <button
                type="button"
                className="settings-key__toggle"
                onClick={() => setKeyVisible((visible) => !visible)}
                aria-label={keyVisible ? "隐藏密钥" : "显示密钥"}
                disabled={provider === "none" || provider === "ollama"}
              >
                {keyVisible ? "隐藏" : "显示"}
              </button>
            </span>
            <span className="settings-field__help">
              留空表示沿用已保存的密钥；密钥只提交到本机后端，接口返回的永远是掩码。
            </span>
          </label>

          <div className="settings-security" role="note">
            <strong>密钥怎么被保护：</strong>
            <ul>
              <li>只存在后端 <code>backend/var/{settings?.storage_file ?? "llm_settings.json"}</code>，不进 git；</li>
              <li>
                {settings?.has_api_key
                  ? settings.key_protection
                  : "现在还没有保存密钥；保存后由 Windows DPAPI 加密，仅当前系统账户可解密"};
              </li>
              <li>页面不写 localStorage / cookie，刷新后需要重新输入才能改；</li>
              <li>
                接口与日志都只出现掩码，像 <code>{settings?.api_key_masked || "sk-…abcd"}</code>。
              </li>
            </ul>
          </div>

          {testResult ? (
            <div className={`settings-test settings-test--${testResult.ok ? "ok" : "fail"}`} role="status">
              {testResult.ok
                ? `连接成功 · ${testResult.provider}/${testResult.model} · ${testResult.latency_ms}ms · 回包「${testResult.sample}」`
                : `连接失败：${testResult.error}`}
            </div>
          ) : null}

          {notice ? <p className="modal__notice">{notice}</p> : null}
          {saveError ? <p className="modal__error">{saveError}</p> : null}
        </div>

        <footer className="modal__foot">
          <button type="button" className="button button--ghost" onClick={handleTest} disabled={testing || provider === "none"}>
            {testing ? "测试中 …" : "测试连接"}
          </button>
          {settings?.has_api_key ? (
            <button type="button" className="button button--danger" onClick={handleClearKey} disabled={saving}>
              清除已保存密钥
            </button>
          ) : null}
          <span className="modal__spacer" />
          <button type="button" className="button button--ghost" onClick={onClose}>
            取消
          </button>
          <button type="button" className="button button--primary" onClick={handleSave} disabled={saving}>
            {saving ? "保存中 …" : "保存并生效"}
          </button>
        </footer>
      </div>
    </div>,
    document.body,
  );
}
