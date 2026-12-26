/** 正文译文阅读器：按段渲染、在「本模块内」滚动时自动续翻
 *
 * 为什么这么做：整篇一次翻完既慢又贵，用户常常只读前几段。
 * 首屏先渲染后端已缓存的前几块，之后两个方向都能续翻：
 * - 顺着读：已译内容的末端进入视野 → 按顺序补下一批（保持阅读连贯）；
 * - 直接拖到底：模块滚到底 → 补末尾那几段（用户正看着的地方先给中文）。
 * 不用窗口滚动当触发器：宽屏下译文在自己的卡片里滚（data-scroll-root），整页是不滚的。
 * 未翻的块显示「第 N 段尚未翻译」+ 英文原文，单段失败不影响其他段。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { fetchContentChunkTranslations } from "../../api/newsDetailApi";
import type { ArticleContent, ContentTranslation, ContentTranslationChunk } from "../../types/newsDetail";

const BATCH_SIZE = 2;
/** 距模块底部多少像素算「到底了」 */
const BOTTOM_THRESHOLD_PX = 240;

interface ContentTranslationReaderProps {
  articleId: string;
  content: ArticleContent;
  contentTranslation: ContentTranslation;
  /** 原文分块（后端已切好），用于渲染未译占位与「看原文」 */
  chunks: string[];
}

export function ContentTranslationReader({
  articleId,
  content,
  contentTranslation,
  chunks,
}: ContentTranslationReaderProps) {
  const [translated, setTranslated] = useState<Record<number, ContentTranslationChunk>>(() => {
    const initial: Record<number, ContentTranslationChunk> = {};
    contentTranslation.chunks.forEach((chunk) => {
      if (chunk.text_zh) initial[chunk.index] = chunk;
    });
    return initial;
  });
  const [loadingIndices, setLoadingIndices] = useState<number[]>([]);
  const [failed, setFailed] = useState(false);
  const [showOriginal, setShowOriginal] = useState(false);
  /** 放大阅读：把这一块浮到整屏（宽度按长文阅读行长收敛），Esc 退出 */
  const [focusMode, setFocusMode] = useState(false);
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  const inFlightRef = useRef(false);

  const total = content.chunk_count;

  /** 顺序方向：最前面还没译的几段 */
  const nextIndices = useMemo(() => {
    const missing: number[] = [];
    for (let index = 0; index < total; index += 1) {
      if (!translated[index]) missing.push(index);
      if (missing.length >= BATCH_SIZE) break;
    }
    return missing;
  }, [total, translated]);

  /** 末尾方向：最后面还没译的几段（用户把模块拖到底时用） */
  const tailIndices = useMemo(() => {
    const missing: number[] = [];
    for (let index = total - 1; index >= 0; index -= 1) {
      if (!translated[index]) missing.push(index);
      if (missing.length >= BATCH_SIZE) break;
    }
    return missing.reverse();
  }, [total, translated]);

  const runBatch = useCallback(
    async (indices: number[]) => {
      if (inFlightRef.current || failed || indices.length === 0) return;
      inFlightRef.current = true;
      setLoadingIndices(indices);
      try {
        const batch = await fetchContentChunkTranslations(articleId, indices);
        setTranslated((current) => {
          const merged = { ...current };
          batch.items.forEach((item) => {
            merged[item.index] = item;
          });
          return merged;
        });
      } catch {
        setFailed(true);
      } finally {
        setLoadingIndices([]);
        inFlightRef.current = false;
      }
    },
    [articleId, failed],
  );

  const loadNext = useCallback(() => runBatch(nextIndices), [nextIndices, runBatch]);
  const loadTail = useCallback(() => runBatch(tailIndices), [tailIndices, runBatch]);

  // 两路触发，都挂在本模块的滚动容器上（窄屏退回整页滚动时挂在窗口上）
  // 1) IntersectionObserver：已译内容末端进入视野 → 顺序补
  // 2) scroll 到底 → 补末尾（用户已经滚过前面，先给他眼前这几段的中文）
  useEffect(() => {
    const node = sentinelRef.current;
    if (!node || nextIndices.length === 0 || failed) return;

    const root = node.closest("[data-scroll-root]");
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) void loadNext();
      },
      { root, rootMargin: "160px 0px" },
    );
    observer.observe(node);

    const scroller = (root as HTMLElement | null) ?? null;
    const onScroll = () => {
      const atBottom = scroller
        ? scroller.scrollTop + scroller.clientHeight >= scroller.scrollHeight - BOTTOM_THRESHOLD_PX
        : window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - BOTTOM_THRESHOLD_PX;
      if (atBottom) void loadTail();
    };
    const target: HTMLElement | Window = scroller ?? window;
    target.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      observer.disconnect();
      target.removeEventListener("scroll", onScroll);
    };
  }, [failed, loadNext, loadTail, nextIndices.length, focusMode]);

  // Esc 退出放大；放大时给 body 加个标记类，避免背景仍能被滚轮带着走
  useEffect(() => {
    if (!focusMode) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setFocusMode(false);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [focusMode]);

  if (!content.ok || !content.text) {
    return (
      <section className="analysis__block">
        <h3 className="analysis__block-title">正文</h3>
        <p className="analysis__note">没有可展示的正文：本条目只有标题，点右侧原站查看。</p>
        {content.note ? <p className="analysis__note">{content.note}</p> : null}
      </section>
    );
  }

  const translatedCount = Object.keys(translated).length;
  const allDone = total > 0 && translatedCount >= total;
  // 顺序续翻的触发点放在「已译内容的末端」，用户不用先把几十段英文占位滚完才补一次
  const firstPending = allDone ? total : (nextIndices[0] ?? total);
  const loadingLabel = loadingIndices.length
    ? loadingIndices[0] === loadingIndices[loadingIndices.length - 1]
      ? `第 ${loadingIndices[0] + 1} 段`
      : `第 ${Math.min(...loadingIndices) + 1}–${Math.max(...loadingIndices) + 1} 段`
    : "";

  const panel = (
    <section
      className={`analysis__block content-reader-panel${focusMode ? " content-reader-panel--focus" : ""}`}
      aria-label="正文译文"
    >
      <div className="content-reader-panel__head">
        <h3 className="analysis__block-title">
          正文译文
          <span className="analysis__block-tag">
            {total > 0 ? `已译 ${translatedCount}/${total} 段 · 模块内滚动续翻` : "按段翻译"}
          </span>
          {content.source === "feed" ? (
            <span
              className="analysis__block-tag analysis__block-tag--muted"
              title={content.note}
            >
              正文来自该站 RSS 全文
            </span>
          ) : null}
        </h3>
        <button
          type="button"
          className="button button--ghost button--sm content-reader-panel__zoom"
          onClick={() => setFocusMode((value) => !value)}
          aria-pressed={focusMode}
          title={focusMode ? "退出放大（Esc）" : "放大阅读，适合长文逐段读"}
        >
          {focusMode ? "退出放大（Esc）" : "放大阅读 ⤢"}
        </button>
      </div>

      <p className="analysis__note">
        原文 {content.chars.toLocaleString()} 字符，按 {content.chunk_size} 字符一段切成 {total} 段；
        在这个卡片里往下滚（页面不会整体翻动），滚到已译内容末端或卡片底部都会自动续翻下一批，
        译文逐段落库，下次打开直接命中。
      </p>

      <div className="content-reader" data-scroll-root={focusMode ? "" : undefined}>
        {Array.from({ length: total }).map((_, index) => {
          const chunk = translated[index];
          const trigger =
            index === firstPending && !allDone && !failed ? (
              <div ref={sentinelRef} className="content-reader__sentinel" aria-hidden="true" />
            ) : null;

          if (chunk) {
            return (
              <div key={index} className="content-reader__chunk">
                <p className="analysis__paragraph analysis__paragraph--body">{chunk.text_zh}</p>
                {showOriginal ? <p className="content-reader__original">{chunks[index]}</p> : null}
              </div>
            );
          }
          if (loadingIndices.includes(index)) {
            return (
              <div key={index} className="content-reader__skeleton" aria-live="polite">
                正在翻译 {loadingLabel} …
              </div>
            );
          }
          return (
            <div key={index} className="content-reader__pending">
              {trigger}
              <p className="analysis__paragraph analysis__paragraph--body">第 {index + 1} 段尚未翻译</p>
              <p className="content-reader__original">{chunks[index]}</p>
            </div>
          );
        })}
      </div>

      {allDone ? <p className="analysis__note">全文 {total} 段已翻译完成。</p> : null}

      {failed ? (
        <p className="analysis__note">
          续翻失败（可能是网络或模型超时）。已翻译的部分照常可读，可以刷新页面重试。
        </p>
      ) : null}

      <div className="content-reader__actions">
        <button type="button" className="button button--ghost" onClick={() => setShowOriginal((value) => !value)}>
          {showOriginal ? "隐藏原文对照" : "显示原文对照"}
        </button>
        {!allDone && !failed ? (
          <button type="button" className="button button--ghost" onClick={() => void loadNext()}>
            立即翻译下一批
          </button>
        ) : null}
      </div>
    </section>
  );

  // 放大时必须挂到 body：祖先里的 overflow:hidden 会把「超大阴影遮罩」和浮层裁掉
  return focusMode ? createPortal(panel, document.body) : panel;
}
