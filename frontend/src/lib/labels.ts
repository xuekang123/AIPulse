/** 展示用文案映射：枚举值 → 中文标签 / 语义色 */

import type { GrowthSource } from "../types/github";
import type { NewsCategory, SourceKind } from "../types/news";

/** 分类兜底文案：目录接口未返回时也能正确渲染（与后端 news_category_catalog 保持一致） */
export const CATEGORY_FALLBACK_META: Record<NewsCategory, { label: string; color: string }> = {
  model_release: { label: "模型发布", color: "#7c5cff" },
  product_launch: { label: "产品与功能", color: "#22c55e" },
  research_paper: { label: "研究与论文", color: "#38bdf8" },
  funding_business: { label: "资本与商业", color: "#f59e0b" },
  policy_safety: { label: "政策与安全", color: "#ef4444" },
  people_interview: { label: "人事与访谈", color: "#ec4899" },
  infrastructure: { label: "算力与基建", color: "#14b8a6" },
  open_source: { label: "开源生态", color: "#a3e635" },
  industry_view: { label: "行业观察", color: "#94a3b8" },
};

export const SOURCE_KIND_LABELS: Record<SourceKind, string> = {
  official_blog: "官方一手",
  news_media: "科技媒体",
  interview: "人物访谈",
  research: "研究论文",
  community: "技术社区",
  social: "社交平台",
  github: "GitHub",
};

export const SOURCE_KIND_COLORS: Record<SourceKind, string> = {
  official_blog: "#7c5cff",
  news_media: "#38bdf8",
  interview: "#ec4899",
  research: "#22d3ee",
  community: "#f59e0b",
  social: "#94a3b8",
  github: "#a3e635",
};

export const GROWTH_SOURCE_LABELS: Record<GrowthSource, string> = {
  snapshot: "快照实测",
  trending_page: "官方 Trending",
  estimate: "新建仓库估算",
};

export const SOURCE_STATUS_LABELS: Record<string, string> = {
  ok: "正常",
  empty: "无新内容",
  failed: "抓取失败",
  fallback: "降级",
};

export const IMPORTANCE_LEVELS = [
  { min: 90, label: "头条级", color: "#ef4444" },
  { min: 80, label: "重要", color: "#f59e0b" },
  { min: 65, label: "值得看", color: "#38bdf8" },
  { min: 0, label: "常规", color: "#64748b" },
];

export function describeImportance(score: number) {
  return IMPORTANCE_LEVELS.find((level) => score >= level.min) ?? IMPORTANCE_LEVELS[IMPORTANCE_LEVELS.length - 1];
}

export const PERIOD_LABELS = {
  daily: "今日涨星",
  weekly: "本周涨星",
} as const;

export const NAV_ITEMS = [
  { path: "/", label: "每日简报", description: "一天的全部结论" },
  { path: "/news", label: "AI 动态", description: "按公司与分类筛选" },
  { path: "/github", label: "GitHub 热榜", description: "日 / 周涨星排行" },
  { path: "/sources", label: "数据源状态", description: "采集健康度与口径" },
] as const;
