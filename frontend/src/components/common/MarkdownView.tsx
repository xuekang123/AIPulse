/** Markdown 渲染：统一处理 README 这类长文（HTML 块、表格、代码块、徽章图片、相对链接）
 *
 * 三个必须处理的现实问题：
 * 1. 大量 GitHub README 用 HTML 排版（`<p align="center">`、`<details>`、徽章 `<img>`），
 *    只靠 CommonMark 会把这些标签原样打成文字，所以接 `rehype-raw`；
 * 2. README 是第三方不受信内容，直接渲染 HTML 有 XSS 风险，因此在 raw 之后立刻跑
 *    `rehype-sanitize`，白名单只放 GitHub 上常见的标签与属性；
 * 3. README 里的相对地址（`./docs/logo.png`、`CONTRIBUTING.md`）在站内会 404，
 *    这里按仓库补成 raw（图片）与 blob（其它链接）的绝对地址，外链一律新窗口打开。
 */

import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import remarkGfm from "remark-gfm";

interface MarkdownViewProps {
  markdown: string;
  /** 仓库全名 owner/repo，用于补全相对地址 */
  repoFullName: string;
}

const RAW_BASE = "https://raw.githubusercontent.com";
const BLOB_BASE = "https://github.com";

/** GitHub README 常见标签的白名单：默认 schema 会去掉 details/picture 等排版标签 */
const README_SANITIZE_SCHEMA = {
  ...defaultSchema,
  tagNames: [
    ...(defaultSchema.tagNames ?? []),
    "details",
    "summary",
    "picture",
    "source",
    "kbd",
    "mark",
    "sub",
    "sup",
    "figure",
    "figcaption",
  ],
  attributes: {
    ...defaultSchema.attributes,
    "*": [...(defaultSchema.attributes?.["*"] ?? []), "align", "id"],
    a: [...(defaultSchema.attributes?.a ?? []), "target", "rel"],
    img: [...(defaultSchema.attributes?.img ?? []), "src", "alt", "width", "height", "align", "loading"],
    source: ["srcSet", "srcset", "media", "type", "width", "height"],
    p: [...(defaultSchema.attributes?.p ?? []), "align"],
    div: [...(defaultSchema.attributes?.div ?? []), "align", "className"],
    code: [...(defaultSchema.attributes?.code ?? []), "className"],
    span: [...(defaultSchema.attributes?.span ?? []), "className"],
    table: [...(defaultSchema.attributes?.table ?? []), "align"],
    th: [...(defaultSchema.attributes?.th ?? []), "align"],
    td: [...(defaultSchema.attributes?.td ?? []), "align"],
  },
};

function resolveUrl(target: string | undefined, base: string): string {
  if (!target) return "";
  if (/^(https?:|data:|mailto:|#)/i.test(target)) return target;
  return `${base}/${target.replace(/^\.?\//, "")}`;
}

export function MarkdownView({ markdown, repoFullName }: MarkdownViewProps) {
  const rawBase = `${RAW_BASE}/${repoFullName}/HEAD`;
  const blobBase = `${BLOB_BASE}/${repoFullName}/blob/HEAD`;

  return (
    <div className="markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeRaw, [rehypeSanitize, README_SANITIZE_SCHEMA]]}
        components={{
          a({ href, children, ...rest }) {
            return (
              <a href={resolveUrl(href, blobBase)} target="_blank" rel="noreferrer noopener" {...rest}>
                {children}
              </a>
            );
          },
          img({ src, alt, ...rest }) {
            return (
              <img
                src={resolveUrl(typeof src === "string" ? src : "", rawBase)}
                alt={alt ?? ""}
                loading="lazy"
                {...rest}
              />
            );
          },
        }}
      >
        {markdown}
      </ReactMarkdown>
    </div>
  );
}
