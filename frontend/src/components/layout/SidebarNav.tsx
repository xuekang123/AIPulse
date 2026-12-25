/** 左侧导航：桌面为固定侧栏，≤1024px 自动变成顶部横向滚动导航 */

import { NavLink, useLocation } from "react-router-dom";
import { NAV_ITEMS } from "../../lib/labels";

/** 详情页也算作它所属的栏目（/article/* 属于 AI 动态，/github/* 属于热榜） */
const SECTION_ALIASES: Record<string, string[]> = {
  "/news": ["/article"],
};

export function SidebarNav() {
  const { pathname } = useLocation();
  const isSectionActive = (path: string) => {
    if (path === "/") return pathname === "/";
    const prefixes = [path, ...(SECTION_ALIASES[path] ?? [])];
    return prefixes.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
  };

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand__mark">AP</span>
        <div>
          <div className="brand__name">AI Pulse</div>
          <div className="brand__tagline">每日 AI 进展 · GitHub 涨星榜</div>
        </div>
      </div>

      <nav className="nav" aria-label="主导航">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === "/"}
            className={`nav__item${isSectionActive(item.path) ? " nav__item--active" : ""}`}
          >
            <span className="nav__label">{item.label}</span>
            <span className="nav__hint">{item.description}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar__footer">
        <div>LangGraph 编排 · FastAPI 提供接口</div>
        <div>所有条目保留原始链接，可回溯核对</div>
      </div>
    </aside>
  );
}
