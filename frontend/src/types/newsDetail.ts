/** 站内详情页类型：与后端 /api/news/{id}/detail 一一对应
 *
 * 三个「来源」字段是这一层最重要的信息：
 * - translation.source：llm = 模型翻译 / machine = 公开机器翻译 / none = 没翻（原文已是中文或通道不可用）
 * - content.source：page = 抓到了原网页正文 / rss = 没抓到，退回 RSS 摘要（明确不是全文）
 * - insight.mode：llm = 模型解读 / rule = 规则速览（不是 AI 解读）
 */

import type { NewsArticle } from "./news";

export type TranslationSource = "llm" | "machine" | "none";

export interface ArticleTranslation {
  title_zh: string;
  summary_zh: string;
  source: TranslationSource;
  model: string;
  note: string;
}

export interface ArticleContent {
  ok: boolean;
  text: string;
  chars: number;
  note: string;
  /** page=直接抓原页面；feed=原页面被人机验证拦住，正文取自该站 RSS 全文；rss=只有摘要 */
  source: "page" | "feed" | "rss";
  /** ok=false 时后端回填的 RSS 摘要，保证左栏不空白 */
  fallback_text: string;
  /** 发布方真实地址（Google News 中转链接会被解析成原文地址）；「打开原文」与内嵌窗口用它 */
  original_url?: string;
  /** true 表示这条入库时是聚合器跳转链接，展示时说明「已解析到原始媒体」 */
  is_aggregator_link?: boolean;
  /** 正文按段翻译的块大小（字符数） */
  chunk_size: number;
  /** 正文共切了多少块；0 表示没有可翻的正文 */
  chunk_count: number;
  /** 原文分块（与译文块一一对应，用于「原文对照」） */
  chunks: string[];
}

export interface ContentTranslationChunk {
  index: number;
  text_zh: string;
  source: TranslationSource;
  model: string;
}

export interface ContentTranslation {
  text_zh: string;
  chars: number;
  /** 正文译文的来源：llm / machine / none */
  source: TranslationSource;
  note: string;
  /** 已缓存的分块译文（首屏通常只有前 2 块） */
  chunks: ContentTranslationChunk[];
}

/** 分块翻译接口的响应：items 是按块号排好序的新译文 */
export interface ContentChunkBatch {
  chunk_size: number;
  chunk_count: number;
  items: ContentTranslationChunk[];
}

export interface InsightEntities {
  companies: string[];
  products: string[];
  numbers: string[];
}

export interface ArticleInsight {
  mode: "llm" | "rule";
  model: string;
  summary_zh: string;
  /** 背景：这件事建立在什么之上（模型模式才有） */
  background_zh: string;
  key_points: string[];
  why_it_matters: string;
  /** 影响面：谁受影响、影响路径是什么（模型模式才有） */
  impact_zh: string;
  /** 后续观察点（模型模式才有） */
  watch_items: string[];
  entities: InsightEntities;
  note: string;
}

export type MediaKind = "web" | "video" | "podcast" | "github";

export interface ArticleMedia {
  kind: MediaKind;
  provider: string;
  embed_url: string;
  /** null = 未知，交给前端试内嵌后降级 */
  can_embed: boolean | null;
  note: string;
  transcript_supported: boolean;
  transcript_note: string;
}

export interface NewsDetailPageData {
  article: NewsArticle;
  translation: ArticleTranslation;
  content: ArticleContent;
  content_translation: ContentTranslation;
  insight: ArticleInsight;
  media: ArticleMedia;
  generated_at: string;
}

/* ---- 分阶段加载（v0.9）：一个页面拆成五块，谁先好谁先渲染 ---- */

/** 阶段一：文章身份信息 + 媒体类型（后端不出网，几十毫秒） */
export interface ArticleOverview {
  article: NewsArticle;
  media: ArticleMedia;
}

/** 阶段二：原文真实地址（聚合器中转链接会被解析成发布方页面） */
export interface ArticleSource {
  url: string;
  is_aggregator_link: boolean;
  /** true = 认得出是聚合器中转链接，但这次没解析成功，只能去外站看 */
  resolve_failed: boolean;
  media: ArticleMedia;
}

/** 阶段四：正文抽取结果 + 首屏已译分块 */
export interface ArticleContentStage {
  content: ArticleContent;
  content_translation: ContentTranslation;
}

/** 列表页批量补译：一次只回一部分，pending 表示还需要再请求几轮 */
export interface ArticleTranslationItem extends ArticleTranslation {
  article_id: string;
}

export interface ArticleTranslationBatch {
  items: ArticleTranslationItem[];
  pending: number;
}

/** 列表页按 article_id 索引译文，卡片组件拿到 undefined 就展示英文原文 */
export type TranslationMap = Record<string, ArticleTranslationItem | undefined>;
