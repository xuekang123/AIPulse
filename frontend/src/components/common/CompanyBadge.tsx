/** 公司徽标：统一展示品牌色与中文名，避免各页面自己拼颜色 */

interface CompanyBadgeProps {
  label: string;
  color: string;
  size?: "sm" | "md";
}

export function CompanyBadge({ label, color, size = "sm" }: CompanyBadgeProps) {
  return (
    <span
      className="badge"
      style={{
        background: `${color}1f`,
        borderColor: `${color}55`,
        color,
        fontSize: size === "sm" ? 11 : 12,
      }}
    >
      <span className="dot" style={{ background: color }} />
      {label}
    </span>
  );
}
