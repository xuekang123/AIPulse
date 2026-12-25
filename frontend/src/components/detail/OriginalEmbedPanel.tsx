/** 右侧「原文窗口」：能内嵌就内嵌，禁止内嵌就明确说明并给按钮，绝不假装加载成功
 *
 * 为什么必须有降级：大量站点（OpenAI、TechCrunch、GitHub）用 X-Frame-Options / CSP 拒绝 iframe，
 * 浏览器不会报错，只会给你一个空白框。这里用「超时没触发 load 就判定可能被拒」的启发式 + 显式提示，
 * 让用户知道是站点限制，而不是本站坏了。
 */

import { useEffect, useRef, useState } from "react";

import type { MediaKind } from "../../types/newsDetail";

interface OriginalEmbedPanelProps {
  /** 原文地址：始终作为「在新窗口打开」与复制链接的兜底 */
  url: string;
  /** 允许内嵌时使用的地址（如 YouTube /embed/、B 站 player），为空则用 url */
  embedUrl?: string;
  /** 后端已知能否内嵌：false 直接走禁止态，null 先试再降级 */
  canEmbed?: boolean | null;
  kind?: MediaKind;
  provider?: string;
  /** 后端给出的能力说明（例如「YouTube 转写需字幕凭据」） */
  note?: string;
  /** 面板标题，默认「原文窗口」 */
  title?: string;
}

const LOAD_TIMEOUT_MS = 9000;

export function OriginalEmbedPanel({
  url,
  embedUrl = "",
  canEmbed = null,
  kind = "web",
  provider = "",
  note = "",
  title = "原文窗口",
}: OriginalEmbedPanelProps) {
  const target = embedUrl || url;
  const declaredBlocked = canEmbed === false || kind === "github";
  const [status, setStatus] = useState<"loading" | "loaded" | "blocked">(declaredBlocked ? "blocked" : "loading");
  const [reloadKey, setReloadKey] = useState(0);
  const previousTarget = useRef(target);

  // 只有目标地址真的换了才重置状态：首次挂载不要重置，否则 iframe 会白载两次
  useEffect(() => {
    if (previousTarget.current === target) return;
    previousTarget.current = target;
    setStatus(declaredBlocked ? "blocked" : "loading");
  }, [target, declaredBlocked]);

  const handleReload = () => {
    setStatus(declaredBlocked ? "blocked" : "loading");
    setReloadKey((key) => key + 1);
  };

  useEffect(() => {
    if (status !== "loading") return;
    const timer = window.setTimeout(() => {
      // 超时仍没有 load 事件：大概率被 X-Frame-Options / CSP 拦了
      setStatus((current) => (current === "loading" ? "blocked" : current));
    }, LOAD_TIMEOUT_MS);
    return () => window.clearTimeout(timer);
  }, [status, reloadKey]);

  const host = (() => {
    try {
      return new URL(url).hostname.replace(/^www\./, "");
    } catch {
      return url;
    }
  })();

  const isMedia = kind === "video" || kind === "podcast";

  return (
    <section className={`embed-panel ${status === "blocked" ? "embed-panel--blocked" : "embed-panel--framed"}`}>
      <div className="embed-panel__head">
        <div className="embed-panel__meta">
          <span className="embed-panel__title">{isMedia ? "音频 / 视频" : title}</span>
          <span className="embed-panel__host">
            {provider && provider !== host ? `${provider} · ${host}` : host}
          </span>
        </div>
        <div className="embed-panel__actions">
          {status === "blocked" ? null : (
            <>
              <button type="button" className="button button--ghost button--sm" onClick={handleReload}>
                重新载入
              </button>
              {/* 有些站点不报错也不触发超时，只是渲染出空白；给用户一个手动切到说明态的口子 */}
              <button
                type="button"
                className="button button--ghost button--sm"
                onClick={() => setStatus("blocked")}
                title="内嵌窗口一片空白时点这里，改成说明与跳转按钮"
              >
                内容空白？
              </button>
            </>
          )}
          <a className="button button--ghost button--sm" href={url} target="_blank" rel="noreferrer noopener">
            原站打开 ↗
          </a>
        </div>
      </div>

      {status === "blocked" ? (
        <div className="embed-panel__blocked">
          <p className="embed-panel__blocked-title">{host} 不允许在本站内嵌显示</p>
          <p className="embed-panel__blocked-text">
            站点用 <code>X-Frame-Options</code> 或 <code>Content-Security-Policy</code> 拒绝了 iframe。
            这是对方的安全策略，不是本站加载失败 —— 因此这里不再占一整屏空白。
          </p>
          <p className="embed-panel__blocked-text">
            在左侧读本站的中文译文与解读，要看原文就点下面这个按钮，会在新标签页打开 {host}。
          </p>
          <a className="button button--primary" href={url} target="_blank" rel="noreferrer noopener">
            在新标签页打开原文 ↗
          </a>
          {declaredBlocked ? null : (
            <button type="button" className="button button--ghost button--sm" onClick={handleReload}>
              再试一次内嵌
            </button>
          )}
          <p className="embed-panel__blocked-path">{url}</p>
        </div>
      ) : (
        <div className="embed-panel__frame-wrap">
          <iframe
            key={reloadKey}
            className="embed-panel__frame"
            src={target}
            title={`${host} 原页`}
            loading="lazy"
            referrerPolicy="no-referrer"
            sandbox="allow-scripts allow-same-origin allow-popups allow-forms"
            onLoad={() => setStatus("loaded")}
          />
          {status === "loading" ? <div className="embed-panel__loading">正在载入 {host} …</div> : null}
        </div>
      )}

      {/* 有些站点既不报错也不触发拦截，只在 iframe 里渲染纯白页：常驻一条说明，别让用户以为本站坏了 */}
      {status === "blocked" ? null : (
        <p className="embed-panel__hint">
          内嵌的是 {host} 的真实网页。若这里一直空白，多数是对方禁止内嵌，点右上「原站打开」在外部阅读。
        </p>
      )}

      {note ? <p className="embed-panel__note">{note}</p> : null}
    </section>
  );
}
