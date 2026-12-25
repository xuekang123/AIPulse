/** 图表统一的暗/亮两套浮层样式：所有色值走 CSS 令牌，避免换主题时出现固定深色描边
 *
 * 之前 Tooltip 直接写死 `#333c50`，在浅色主题下就成了一圈「黑边」，正是验收里点出来的问题。
 */

import type { CSSProperties } from "react";

export const CHART_TOOLTIP_STYLE: CSSProperties = {
  background: "var(--surface-raised)",
  border: "1px solid var(--border-strong)",
  borderRadius: 10,
  fontSize: 12,
  color: "var(--text-primary)",
  boxShadow: "var(--shadow-pop)",
};

/** 柱图/饼图 hover 的游标底色：用极淡的语义 tint，深色浅色都不刺眼 */
export const CHART_CURSOR_STYLE = { fill: "var(--tint-2)" };
