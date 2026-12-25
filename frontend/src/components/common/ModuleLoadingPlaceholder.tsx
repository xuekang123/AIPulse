/** 模块级加载占位：只在自己这一块显示骨架，不阻塞同页其他模块
 *
 * 和整页 LoadingSkeleton 的区别：详情页拆成五块并行加载后，先回来的模块要立刻能读，
 * 慢的模块（正文抓取、AI 解读）各自在自己的位置上「转」，用户能看见进度而不是一片白。
 * 文案写清「在等什么」，避免看起来像卡死。
 */

interface ModuleLoadingPlaceholderProps {
  /** 正在等什么，例如「正在抓取原文并翻译首屏」 */
  label: string;
  rows?: number;
  height?: number;
  /** 失败后可重试：传了就显示「重试」按钮 */
  onRetry?: () => void;
}

export function ModuleLoadingPlaceholder({
  label,
  rows = 3,
  height = 84,
  onRetry,
}: ModuleLoadingPlaceholderProps) {
  return (
    <div className="module-loading" aria-busy="true" aria-live="polite">
      <p className="module-loading__label">{label}</p>
      <div className="module-loading__skeletons">
        {Array.from({ length: rows }).map((_, index) => (
          <div key={index} className="skeleton" style={{ height }} />
        ))}
      </div>
      {onRetry ? (
        <button type="button" className="button button--ghost button--sm" onClick={onRetry}>
          重试这一块
        </button>
      ) : null}
    </div>
  );
}
