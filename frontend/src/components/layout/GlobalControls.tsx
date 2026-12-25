/** 全局控制区：主题切换 + 模型配置入口（每个页面都通过 TopBar 拿到，保持一致的位置） */

import { useState } from "react";
import { LlmSettingsModal } from "../settings/LlmSettingsModal";
import { AccentPicker } from "./AccentPicker";
import { ThemeSwitcher } from "./ThemeSwitcher";

export function GlobalControls() {
  // ?settings=1 直达配置弹窗：方便文档/截图引用，也方便用户把链接发给同事排查 key 配置
  const [settingsOpen, setSettingsOpen] = useState(() => {
    if (typeof window === "undefined") return false;
    return new URLSearchParams(window.location.search).get("settings") === "1";
  });

  return (
    <div className="topbar__controls">
      <ThemeSwitcher />
      <AccentPicker />
      <button
        type="button"
        className="button button--ghost button--icon"
        onClick={() => setSettingsOpen(true)}
        title="模型配置：填写 API Key 后启用 AI 摘要"
      >
        <span aria-hidden="true">⚙</span>
        <span className="button__label">模型配置</span>
      </button>
      <LlmSettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}
