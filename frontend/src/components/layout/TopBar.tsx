/** 顶部栏：页面标题 + 副标题 + 右侧操作区（页面自有操作 + 全局的主题/模型配置） */

import type { ReactNode } from "react";
import { GlobalControls } from "./GlobalControls";

interface TopBarProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}

export function TopBar({ title, subtitle, actions }: TopBarProps) {
  return (
    <header className="topbar">
      <div className="topbar__inner">
        <div className="topbar__titles">
          <h1 className="topbar__title">{title}</h1>
          {subtitle ? <p className="topbar__subtitle">{subtitle}</p> : null}
        </div>
        <div className="topbar__actions">
          {actions}
          <GlobalControls />
        </div>
      </div>
    </header>
  );
}
