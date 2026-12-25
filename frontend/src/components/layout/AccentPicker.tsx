/** 强调色选择：四套主题色（紫罗兰 / 海蓝 / 翡翠 / 玫红），与明暗模式正交组合 */

import { useTheme, type AccentName } from "../../context/ThemeContext";

const ACCENTS: Array<{ name: AccentName; label: string }> = [
  { name: "violet", label: "紫罗兰" },
  { name: "ocean", label: "海蓝" },
  { name: "emerald", label: "翡翠" },
  { name: "rose", label: "玫红" },
];

export function AccentPicker() {
  const { accent, setAccent } = useTheme();
  return (
    <div className="accent-picker" role="group" aria-label="主题色">
      {ACCENTS.map((item) => (
        <button
          key={item.name}
          type="button"
          className="accent-picker__dot"
          data-accent-swatch={item.name}
          aria-label={`主题色：${item.label}`}
          aria-pressed={accent === item.name}
          title={`主题色：${item.label}`}
          onClick={() => setAccent(item.name)}
        />
      ))}
    </div>
  );
}
