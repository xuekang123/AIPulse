/** README 卡：整篇 Markdown 在卡内滚动，顶部常驻文件名、章节大纲与「原文 README」入口
 *
 * 长 README 最怕两件事：一是把整页顶成几万像素（页面永远滚不到底），
 * 二是想找某一节只能靠肉眼翻。这里用「卡内滚动 + 章节跳转」解决：
 * 点大纲里的章节，会在卡内滚到对应的标题（用文本匹配，不依赖 markdown 生成 id）。
 *
 * v0.11：README 里的同仓库链接（最常见的是顶部的中英文切换）不再新开窗口，
 * 而是由父组件在同一张卡里换文档；此时标题区多一行面包屑与「返回」。
 */

import { useCallback, useRef } from "react";

import { formatNumber } from "../../../lib/formatters";
import type { RepoReadme } from "../../../types/githubRepoDetail";
import { MarkdownView } from "../../common/MarkdownView";

interface RepoReadmeCardProps {
  readme: RepoReadme;
  repoFullName: string;
  onReload: () => void;
  /** 点到同仓库 markdown 时，在卡内打开 */
  onOpenDoc: (path: string) => void;
  /** 从子文档返回上一层（回到主 README 或上一个文档） */
  onBack: () => void;
  /** 是否处在「从 README 点进来的子文档」里 */
  inSubDoc: boolean;
  /** 当前文档路径（用于面包屑与 key） */
  docPath: string;
}

export function RepoReadmeCard({
  readme,
  repoFullName,
  onReload,
  onOpenDoc,
  onBack,
  inSubDoc,
  docPath,
}: RepoReadmeCardProps) {
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const jumpTo = useCallback((title: string) => {
    const container = scrollRef.current;
    if (!container) return;
    const headings = Array.from(container.querySelectorAll("h1, h2, h3"));
    const target = headings.find((heading) => (heading.textContent ?? "").trim() === title.trim());
    target?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  return (
    <section className="card repo-readme">
      <header className="repo-readme__head">
        <div className="repo-readme__titles">
          {inSubDoc ? (
            <button type="button" className="repo-readme__back" onClick={onBack}>
              ← 返回 README
            </button>
          ) : null}
          <h2 className="repo-readme__title">{inSubDoc ? docPath : "README"}</h2>
          <span className="repo-readme__meta">
            {readme.available
              ? `${readme.filename} · ${formatNumber(readme.char_count)} 字符 · ${readme.outline.length} 个章节`
              : "没有可展示的 README"}
          </span>
        </div>
        <div className="repo-readme__actions">
          <button type="button" className="button button--ghost button--sm" onClick={onReload}>
            重新抓取
          </button>
          {readme.raw_url ? (
            <a className="button button--ghost button--sm" href={readme.raw_url} target="_blank" rel="noreferrer noopener">
              原文 README ↗
            </a>
          ) : null}
        </div>
      </header>

      {readme.available && readme.outline.length > 0 ? (
        <div className="repo-readme__outline">
          {readme.outline.map((item, index) => (
            <button
              key={`${item.title}-${index}`}
              type="button"
              className={`repo-readme__outline-item repo-readme__outline-item--h${item.level}`}
              onClick={() => jumpTo(item.title)}
              title={item.title}
            >
              {item.title}
            </button>
          ))}
        </div>
      ) : null}

      <div className="repo-readme__scroll" ref={scrollRef} data-scroll-root="" key={docPath || "main"}>
        {readme.available ? (
          <MarkdownView
            markdown={readme.text}
            repoFullName={repoFullName}
            docPath={docPath || readme.filename}
            onOpenDoc={onOpenDoc}
          />
        ) : (
          <p className="repo-readme__empty">{readme.note || "这个仓库没有 README。"}</p>
        )}
      </div>

      {readme.note && readme.available ? <p className="repo-readme__note">{readme.note}</p> : null}
    </section>
  );
}
