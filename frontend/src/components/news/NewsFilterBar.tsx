/** 新闻筛选栏：公司（按地区分组，每组占一行）/ 分类 / 渠道 / 时间窗 / 关键词。
 *
 * 布局约定（对应验收反馈）：
 * - 每个筛选维度独占一行，行内横向排列、不换行（超出则行内横向滚动）；
 * - 每一行都有自己的「全部」，不与其它维度混排；
 * - 公司的地区分组各占一行，「全部」单独一行放在最前。
 */

import { useEffect, useState } from "react";
import { useCatalogContext } from "../../context/CatalogContext";
import { SelectMenu } from "../common/SelectMenu";
import type { CatalogOption } from "../../types/catalog";

export interface NewsFilterState {
  company: string;
  category: string;
  sourceKind: string;
  keyword: string;
  lookbackHours: number;
}

interface NewsFilterBarProps {
  value: NewsFilterState;
  onChange: (patch: Partial<NewsFilterState>) => void;
  onReset: () => void;
  /** 满足条件的总条数（后端 total） */
  total: number;
  /** 当前已加载到前端的条数 */
  loadedCount?: number;
}

const LOOKBACK_OPTIONS = [
  { value: 0, label: "跟随日报口径", hint: "新闻 24h / 官方 72h / 访谈 7 天" },
  { value: 24, label: "近 24 小时", hint: "只看当天" },
  { value: 72, label: "近 3 天" },
  { value: 168, label: "近 7 天" },
  { value: 720, label: "近 30 天" },
];

export function NewsFilterBar({ value, onChange, onReset, total, loadedCount }: NewsFilterBarProps) {
  const { catalog } = useCatalogContext();
  const [keywordDraft, setKeywordDraft] = useState(value.keyword);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (keywordDraft !== value.keyword) onChange({ keyword: keywordDraft });
    }, 400);
    return () => window.clearTimeout(timer);
  }, [keywordDraft, value.keyword, onChange]);

  const companiesByGroup = (catalog?.companies ?? []).reduce<Array<{ group: string; companies: CatalogOption[] }>>(
    (groups, company) => {
      const groupName = company.group ?? "其他";
      const existing = groups.find((item) => item.group === groupName);
      if (existing) {
        existing.companies.push(company);
      } else {
        groups.push({ group: groupName, companies: [company] });
      }
      return groups;
    },
    [],
  );

  const renderChips = (options: CatalogOption[], activeKey: string, onPick: (key: string) => void) =>
    options.map((option) => (
      <button
        key={option.key}
        type="button"
        className={`chip${activeKey === option.key ? " chip--active" : ""}`}
        onClick={() => onPick(option.key)}
        title={option.description}
      >
        {option.color ? (
          <span className="chip__dot" style={{ color: option.color, background: option.color }} />
        ) : null}
        {option.label}
      </button>
    ));

  return (
    <section className="card card--compact filter-bar">
      <div className="filter-bar__toolbar">
        <label className="field">
          <span aria-hidden="true">🔍</span>
          <input
            type="search"
            value={keywordDraft}
            placeholder="搜索标题 / 摘要关键词，如 Claude、芯片、访谈"
            onChange={(event) => setKeywordDraft(event.target.value)}
            aria-label="关键词搜索"
          />
        </label>
        <SelectMenu
          ariaLabel="时间范围"
          prefix="时间窗"
          value={value.lookbackHours}
          options={LOOKBACK_OPTIONS}
          onChange={(next) => onChange({ lookbackHours: Number(next) })}
        />
        <button type="button" className="button button--ghost" onClick={onReset}>
          重置筛选
        </button>
        <span className="filter-bar__summary">
          命中 {total} 条{typeof loadedCount === "number" ? ` · 已加载 ${loadedCount} 条` : ""}
        </span>
      </div>

      <div className="filter-line">
        <span className="filter-line__label">公司</span>
        <div className="filter-line__body">
          <div className="chip-line">
            <button
              type="button"
              className={`chip chip--all${value.company === "" ? " chip--active" : ""}`}
              onClick={() => onChange({ company: "" })}
            >
              全部
            </button>
            <span className="chip-line__note">共 {catalog?.companies.length ?? 0} 家，按地区分组</span>
          </div>
          {companiesByGroup.map(({ group, companies }) => (
            <div className="chip-line" key={group}>
              <span className="chip-line__group">{group}</span>
              <div className="chip-line__scroll">
                {renderChips(companies, value.company, (key) => onChange({ company: key }))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="filter-line">
        <span className="filter-line__label">分类</span>
        <div className="filter-line__body">
          <div className="chip-line">
            <button
              type="button"
              className={`chip chip--all${value.category === "" ? " chip--active" : ""}`}
              onClick={() => onChange({ category: "" })}
            >
              全部
            </button>
            <div className="chip-line__scroll">
              {renderChips(catalog?.categories ?? [], value.category, (key) => onChange({ category: key }))}
            </div>
          </div>
        </div>
      </div>

      <div className="filter-line">
        <span className="filter-line__label">渠道</span>
        <div className="filter-line__body">
          <div className="chip-line">
            <button
              type="button"
              className={`chip chip--all${value.sourceKind === "" ? " chip--active" : ""}`}
              onClick={() => onChange({ sourceKind: "" })}
            >
              全部
            </button>
            <div className="chip-line__scroll">
              {renderChips(catalog?.source_kinds ?? [], value.sourceKind, (key) => onChange({ sourceKind: key }))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
