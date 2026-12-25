/** 区块标题：标题 + 说明 + 右侧操作，保证各页面标题层级一致 */

import type { ReactNode } from "react";

interface SectionHeaderProps {
  title: string;
  hint?: string;
  action?: ReactNode;
}

export function SectionHeader({ title, hint, action }: SectionHeaderProps) {
  return (
    <div className="section-header">
      <h2 className="section-header__title">{title}</h2>
      {hint ? <span className="section-header__hint">{hint}</span> : null}
      {action ? <div className="section-header__action">{action}</div> : null}
    </div>
  );
}
