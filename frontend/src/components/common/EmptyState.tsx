/** 空状态：无数据时给一句可执行的下一步，而不是空白 */

import type { ReactNode } from "react";

interface EmptyStateProps {
  title: string;
  description?: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="empty-state">
      <span className="empty-state__title">{title}</span>
      {description ? <span>{description}</span> : null}
      {action}
    </div>
  );
}
