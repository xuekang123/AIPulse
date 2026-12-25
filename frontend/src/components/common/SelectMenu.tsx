/** 通用下拉选择：原生 select 无法跟随主题、样式在各浏览器也不一致，这里自己实现一个 listbox */

import { useCallback, useEffect, useId, useRef, useState } from "react";

export interface SelectOption<T extends string | number> {
  value: T;
  label: string;
  hint?: string;
}

interface SelectMenuProps<T extends string | number> {
  value: T;
  options: Array<SelectOption<T>>;
  onChange: (value: T) => void;
  ariaLabel: string;
  /** 触发器前缀，例如「时间窗」；不传则只显示当前值 */
  prefix?: string;
  size?: "sm" | "md";
}

export function SelectMenu<T extends string | number>({
  value,
  options,
  onChange,
  ariaLabel,
  prefix,
  size = "md",
}: SelectMenuProps<T>) {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(() => Math.max(0, options.findIndex((o) => o.value === value)));
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const listboxId = useId();
  const current = options.find((option) => option.value === value);

  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (!wrapperRef.current?.contains(event.target as Node)) close();
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open, close]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        close();
        return;
      }
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        setActiveIndex((index) => {
          const next = event.key === "ArrowDown" ? index + 1 : index - 1;
          return Math.min(options.length - 1, Math.max(0, next));
        });
      }
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        const option = options[activeIndex];
        if (option) {
          onChange(option.value);
          close();
        }
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, options, activeIndex, onChange, close]);

  return (
    <div className={`select-menu select-menu--${size}`} ref={wrapperRef}>
      <button
        type="button"
        className="select-menu__trigger"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listboxId}
        aria-label={ariaLabel}
        onClick={() => {
          setActiveIndex(Math.max(0, options.findIndex((option) => option.value === value)));
          setOpen((previous) => !previous);
        }}
      >
        {prefix ? <span className="select-menu__prefix">{prefix}</span> : null}
        <span className="select-menu__value">{current?.label ?? "请选择"}</span>
        <span className={`select-menu__chevron${open ? " select-menu__chevron--open" : ""}`} aria-hidden="true">
          ▾
        </span>
      </button>

      {open ? (
        <ul className="select-menu__list" role="listbox" id={listboxId} aria-label={ariaLabel}>
          {options.map((option, index) => {
            const selected = option.value === value;
            return (
              <li key={String(option.value)} role="none">
                <button
                  type="button"
                  role="option"
                  aria-selected={selected}
                  className={`select-menu__option${selected ? " select-menu__option--selected" : ""}${
                    index === activeIndex ? " select-menu__option--active" : ""
                  }`}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => {
                    onChange(option.value);
                    close();
                  }}
                >
                  <span>{option.label}</span>
                  {option.hint ? <span className="select-menu__hint">{option.hint}</span> : null}
                  {selected ? <span className="select-menu__check" aria-hidden="true">✓</span> : null}
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}
