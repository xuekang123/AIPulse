/** 主题上下文：dark / light / system 三档明暗 + 四套强调色（accent），解析结果写到 <html data-theme data-accent> */

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type ThemeMode = "dark" | "light" | "system";
export type ResolvedTheme = "dark" | "light";
/** 强调色（主题色）：只换 accent 系令牌，不改结构色，避免出现半深半浅的脏色块 */
export type AccentName = "violet" | "ocean" | "emerald" | "rose";

const THEME_STORAGE_KEY = "ai-pulse.theme";
const ACCENT_STORAGE_KEY = "ai-pulse.accent";

interface ThemeContextValue {
  mode: ThemeMode;
  resolved: ResolvedTheme;
  accent: AccentName;
  setMode: (mode: ThemeMode) => void;
  setAccent: (accent: AccentName) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

function isThemeMode(value: string | null): value is ThemeMode {
  return value === "light" || value === "dark" || value === "system";
}

function isAccentName(value: string | null): value is AccentName {
  return value === "violet" || value === "ocean" || value === "emerald" || value === "rose";
}

function readStoredMode(): ThemeMode {
  if (typeof window === "undefined") return "dark";
  // ?theme=light 直接锁定主题：方便分享链接、嵌入看板和截图验收时固定外观
  const fromQuery = new URLSearchParams(window.location.search).get("theme");
  if (isThemeMode(fromQuery)) return fromQuery;
  const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
  return isThemeMode(stored) ? stored : "dark";
}

function readStoredAccent(): AccentName {
  if (typeof window === "undefined") return "violet";
  const fromQuery = new URLSearchParams(window.location.search).get("accent");
  if (isAccentName(fromQuery)) return fromQuery;
  const stored = window.localStorage.getItem(ACCENT_STORAGE_KEY);
  return isAccentName(stored) ? stored : "violet";
}

function systemPrefersDark(): boolean {
  if (typeof window === "undefined" || !window.matchMedia) return true;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<ThemeMode>(readStoredMode);
  const [accent, setAccentState] = useState<AccentName>(readStoredAccent);
  const [systemDark, setSystemDark] = useState<boolean>(systemPrefersDark);

  // 跟随系统时，系统切换要实时反映，不能等刷新
  useEffect(() => {
    if (!window.matchMedia) return;
    const query = window.matchMedia("(prefers-color-scheme: dark)");
    const listener = (event: MediaQueryListEvent) => setSystemDark(event.matches);
    query.addEventListener("change", listener);
    return () => query.removeEventListener("change", listener);
  }, []);

  const resolved: ResolvedTheme = mode === "system" ? (systemDark ? "dark" : "light") : mode;

  useEffect(() => {
    document.documentElement.dataset.theme = resolved;
    document.documentElement.style.colorScheme = resolved;
  }, [resolved]);

  useEffect(() => {
    document.documentElement.dataset.accent = accent;
  }, [accent]);

  const setMode = useCallback((next: ThemeMode) => {
    setModeState(next);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      /* 隐私模式下写不了本地存储，本次会话仍然生效 */
    }
  }, []);

  const setAccent = useCallback((next: AccentName) => {
    setAccentState(next);
    try {
      window.localStorage.setItem(ACCENT_STORAGE_KEY, next);
    } catch {
      /* 同上：写不进去也不影响本次会话 */
    }
  }, []);

  const value = useMemo(
    () => ({ mode, resolved, accent, setMode, setAccent }),
    [mode, resolved, accent, setMode, setAccent],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme 必须在 ThemeProvider 内使用");
  }
  return context;
}
