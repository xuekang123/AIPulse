/** 统一的折叠箭头：为什么不用字符 ⌄ / ⌃
 *
 * 字符箭头的基线来自字体本身，和中文文字混排时会「文字贴着按钮中线、箭头却偏高/偏低」，
 * 不同系统字体下还会出现大小不一。改用 SVG 后箭头由 viewBox 决定几何形状，
 * 配合 `align-items: center` 与 `vertical-align: middle`，文字与箭头始终在同一条中线上。
 */

interface ChevronIconProps {
  direction: "up" | "down";
  className?: string;
}

export function ChevronIcon({ direction, className = "" }: ChevronIconProps) {
  return (
    <svg
      className={`chevron-icon ${className}`.trim()}
      viewBox="0 0 16 16"
      width="14"
      height="14"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {direction === "up" ? <path d="M3.5 10.5 8 6l4.5 4.5" /> : <path d="M3.5 5.5 8 10l4.5-4.5" />}
    </svg>
  );
}
