/** Markdown 渲染：统一处理 README 这类长文（HTML 块、表格、代码块、徽章图片、相对链接）
 *
 * 三个必须处理的现实问题：
 * 1. 大量 GitHub README 用 HTML 排版（`<p align="center">`、`<details>`、徽章 `<img>`），
 *    只靠 CommonMark 会把这些标签原样打成文字，所以接 `rehype-raw`；
 * 2. README 是第三方不受信内容，直接渲染 HTML 有 XSS 风险，因此在 raw 之后立刻跑
 *    `rehype-sanitize`，白名单只放 GitHub 上常见的标签与属性；
 * 3. README 里的相对地址（`./docs/logo.png`、`CONTRIBUTING.md`）在站内会 404，
 *    这里按仓库补成 raw（图片）与 blob（其它链接）的绝对地址。
 *
 * 链接分三类处理（v0.11）：
 * - `#章节` → 在当前滚动容器内跳转，不改变地址栏、不跳出页面；
 * - 同仓库的 markdown（`README.md`、`README.zh-CN.md`、`docs/guide.md`）→ 交给 `onOpenDoc`
 *   在当前卡片内打开（中英文切换不该把人踢去 GitHub）；
 * - 其余外链 → 新窗口打开。
 */

import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import remarkGfm from "remark-gfm";

interface MarkdownViewProps {
  markdown: string;
  /** 仓库全名 owner/repo，用于补全相对地址 */
  repoFullName: string;
  /** 当前文档在仓库里的路径（空 = 主 README），相对链接以它为基准 */
  docPath?: string;
  /** 点到同仓库 markdown 时回调：由调用方在当前模块内换文档 */
  onOpenDoc?: (path: string) => void;
}

const RAW_BASE = "https://raw.githubusercontent.com";
const BLOB_BASE = "https://github.com";
const DOC_EXTENSIONS = [".md", ".markdown", ".mdx", ".rst"];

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

/** 把 `./docs/x.md`、`README.zh-CN.md` 这类相对地址按当前文档所在目录拼成仓库内路径 */
function resolveRepoPath(href: string, docPath: string): string {
  const baseDir = docPath.includes("/") ? docPath.slice(0, docPath.lastIndexOf("/")) : "";
  const segments = (baseDir ? `${baseDir}/${href}` : href).split("/");
  const stack: string[] = [];
  segments.forEach((segment) => {
    if (!segment || segment === ".") return;
    if (segment === "..") stack.pop();
    else stack.push(segment);
  });
  return stack.join("/");
}

/** 判断链接是不是「同仓库的 markdown 文档」，是则返回仓库内路径 */
export function detectRepoDocPath(
  href: string,
  repoFullName: string,
  docPath: string,
): string | null {
  if (!href || href.startsWith("#") || /^(mailto:|tel:|javascript:)/i.test(href)) return null;

  let candidate = href;
  if (/^https?:\/\//i.test(href)) {
    // 已经是 github.com/{repo}/blob/HEAD/... 的形式：剥掉前缀，只留仓库内路径
    const marker = `github.com/${repoFullName}/blob/`;
    const index = href.indexOf(marker);
    if (index < 0) return null;
    candidate = href.slice(index + marker.length);
    candidate = candidate.replace(/^[^/]+\//, ""); // 去掉分支名（HEAD / main / v1.2）
  } else if (candidate.startsWith("/")) {
    return null; // 站点绝对路径不是仓库文件
  } else {
    candidate = resolveRepoPath(candidate.split(/[?#]/)[0], docPath);
  }

  const pathOnly = candidate.split(/[?#]/)[0];
  if (!pathOnly) return null;
  if (!DOC_EXTENSIONS.some((extension) => pathOnly.toLowerCase().endsWith(extension))) return null;
  return pathOnly;
}

/** GitHub 的标题锚点规则：小写、去标点、空格变连字符 */
function slugifyHeading(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .replace(/[`*_~]/g, "")
    .replace(/[^\w\u4e00-\u9fa5\s-]/g, "")
    .replace(/\s+/g, "-");
}

/** 在最近的滚动容器里跳到某个标题：优先 id，其次按标题文本匹配 */
function scrollToAnchor(anchor: string, from: HTMLElement | null): void {
  if (!from) return;
  const container = from.closest("[data-scroll-root]") ?? from.ownerDocument.body;
  const byId = container.querySelector<HTMLElement>(`[id="${CSS.escape(anchor)}"]`);
  if (byId) {
    byId.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  const wanted = anchor.replace(/^#/, "").toLowerCase();
  const headings = Array.from(container.querySelectorAll<HTMLElement>("h1, h2, h3, h4"));
  const target = headings.find((heading) => slugifyHeading(heading.textContent ?? "") === wanted);
  target?.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function MarkdownView({ markdown, repoFullName, docPath = "", onOpenDoc }: MarkdownViewProps) {
  const rawBase = `${RAW_BASE}/${repoFullName}/HEAD`;
  const blobBase = `${BLOB_BASE}/${repoFullName}/blob/HEAD`;

  return (
    <div className="markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeRaw, [rehypeSanitize, README_SANITIZE_SCHEMA]]}
        components={{
          a({ href, children, ...rest }) {
            const docTarget = href ? detectRepoDocPath(href, repoFullName, docPath) : null;

            if (docTarget && onOpenDoc) {
              return (
                <a
                  href={`${blobBase}/${docTarget}`}
                  title={`在站内打开 ${docTarget}`}
                  onClick={(event) => {
                    event.preventDefault();
                    onOpenDoc(docTarget);
                  }}
                  {...rest}
                >
                  {children}
                </a>
              );
            }

            return (
              <a
                href={resolveUrl(href, blobBase)}
                target="_blank"
                rel="noreferrer noopener"
                onClick={(event) => {
                  if (href && href.startsWith("#")) {
                    event.preventDefault();
                    scrollToAnchor(href, event.currentTarget);
                  }
                }}
                {...rest}
              >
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
