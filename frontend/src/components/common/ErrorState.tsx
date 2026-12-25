/** 错误态：把后端返回的错误文案直接透出，并给出重试入口 */

interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div className="error-state">
      <span style={{ fontSize: 15, fontWeight: 600 }}>加载失败</span>
      <span style={{ maxWidth: "60ch" }}>{message}</span>
      {onRetry ? (
        <button type="button" className="button" onClick={onRetry}>
          重新加载
        </button>
      ) : null}
    </div>
  );
}
