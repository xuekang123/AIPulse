/** 详情页左右分栏骨架：左侧本站解析、右侧原文内嵌
 *
 * 只负责布局，不关心内容 —— 后续做移动端时改这一个文件的 CSS 就能变成上下堆叠，
 * 页面组件（文章 / 仓库）都可以直接复用。
 *
 * fill=true 时两列等高、各自内部滚动：详情页不希望整页一直往下滚，
 * 左侧译文滚自己的、右侧原站页面滚自己的，页头与解读始终留在原位。
 * 真正的滚动容器由页面在卡片上标 data-scroll-root（正文阅读器会把它当作 IntersectionObserver 的 root）。
 */

import type { ReactNode } from "react";

interface DetailSplitLayoutProps {
  analysis: ReactNode;
  source: ReactNode;
  /** 是否撑满剩余高度并让两列内部滚动（宽屏详情页用；窄屏自动退回整页滚动） */
  fill?: boolean;
}

export function DetailSplitLayout({ analysis, source, fill = false }: DetailSplitLayoutProps) {
  return (
    <div className={`detail-layout ${fill ? "detail-layout--fill" : ""}`.trim()}>
      <div className="detail-layout__analysis">{analysis}</div>
      <div className="detail-layout__source">{source}</div>
    </div>
  );
}
