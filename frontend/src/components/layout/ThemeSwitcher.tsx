/** 主题切换器：深色 / 浅色 / 跟随系统，三档分段按钮（移动端自动收成图标） */

import { useTheme, type ThemeMode } from "../../context/ThemeContext";

const OPTIONS: Array<{ mode: ThemeMode; label: string; icon: string; title: string }> = [
  { mode: "dark", label: "深色", icon: "🌙", title: "深色主题" },
  { mode: "light", label: "浅色", icon: "☀️", title: "浅色主题" },
  { mode: "system", label: "系统", icon: "🖥️", title: "跟随系统" },
];

export function ThemeSwitcher() {
  const { mode, setMode } = useTheme();
  return (
    <div className="theme-switch" role="group" aria-label="主题切换">
      {OPTIONS.map((option) => (
        <button
          key={option.mode}
          type="button"
          className={`theme-switch__item${mode === option.mode ? " theme-switch__item--active" : ""}`}
          onClick={() => setMode(option.mode)}
          title={option.title}
          aria-pressed={mode === option.mode}
        >
          <span aria-hidden="true">{option.icon}</span>
          <span className="theme-switch__label">{option.label}</span>
        </button>
      ))}
    </div>
  );
}
