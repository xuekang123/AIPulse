/** 日报头条卡：一眼看到今天的结论（头条、总览、要点）与数据新鲜度 / 收录口径
 *
 * 「要点」是日报层的一句话结论，原本没有链接；现在每条要点都带 slug 溯源（takeaway_refs），
 * 规则模式下可直接跳到对应的站内详情页，模型归纳模式下如实说明「没有单条来源」。
 */

import { Link } from "react-router-dom";

import type { DailyDigest } from "../../types/digest";
import { formatDateTime, formatWeekday } from "../../lib/formatters";

interface DigestHeroCardProps {
  digest: DailyDigest;
  onRefresh: () => void;
  isRefreshing: boolean;
  refreshMessage: string | null;
}

export function DigestHeroCard({ digest, onRefresh, isRefreshing, refreshMessage }: DigestHeroCardProps) {
  const isLlmSummary = digest.summary_mode === "llm";
  const refs = digest.takeaway_refs ?? [];
  const refByIndex = new Map(refs.map((ref) => [ref.index, ref]));
  const hasAnyRef = refs.length > 0;

  return (
    <section className="card digest-hero">
      <div className="digest-hero__meta">
        <span className="badge badge--summary-llm">
          {digest.digest_date} · {formatWeekday(digest.generated_at)}
        </span>
        <span>生成于 {formatDateTime(digest.generated_at)}</span>
        <span>摘要模型：{digest.llm_model}</span>
        <span className={isLlmSummary ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
          {isLlmSummary ? `AI 摘要 ${digest.summary_llm_count} 条` : "原文摘录（未启用模型）"}
        </span>
        <span className={digest.is_fresh ? "badge badge--fresh" : "badge badge--stale"}>
          {digest.is_fresh ? "当日新鲜数据" : "历史快照"}
        </span>
        <button type="button" className="button button--primary digest-hero__refresh" onClick={onRefresh} disabled={isRefreshing}>
          {isRefreshing ? "正在抓取 …" : "刷新数据"}
        </button>
      </div>

      <h2 className="digest-hero__headline">{digest.headline || "今天还没有生成头条，点击右上角刷新数据"}</h2>
      {digest.overview ? <p className="digest-hero__overview">{digest.overview}</p> : null}

      <p className="pill-note">
        收录口径：新闻近 {digest.news_window_hours} 小时 · 官方博客近 {digest.official_window_hours} 小时 ·
        人物访谈近 {Math.round(digest.interview_window_hours / 24)} 天（播客周更，窗口更长才不会永远为空）
      </p>

      {digest.key_takeaways.length > 0 ? (
        <>
          <p className="takeaway-list__caption">
            以下 {digest.key_takeaways.length} 条是<strong>日报层结论</strong>（由当天条目归纳得出），不是新闻条目本身；
            规则模式下每条都标注它出自哪一条，可点进站内详情页看译文与解读。
          </p>
          <ul className="takeaway-list">
            {digest.key_takeaways.map((takeaway, index) => {
              const ref = refByIndex.get(index);
              return (
                <li key={takeaway} className="takeaway-list__item">
                  <span className="takeaway-list__index">{String(index + 1).padStart(2, "0")}</span>
                  <span className="takeaway-list__text">{takeaway}</span>
                  {hasAnyRef ? (
                    ref && ref.kind === "news" && ref.news_id ? (
                      <Link className="takeaway-list__ref" to={`/article/${ref.news_id}`}>
                        出处 →
                      </Link>
                    ) : ref && ref.repo_full_name ? (
                      <Link className="takeaway-list__ref" to={`/github/${ref.repo_full_name}`}>
                        仓库详情 →
                      </Link>
                    ) : ref ? (
                      <Link className="takeaway-list__ref" to="/github">
                        榜单统计 →
                      </Link>
                    ) : (
                      <span className="takeaway-list__ref takeaway-list__ref--none">模型归纳，无单条来源</span>
                    )
                  ) : null}
                </li>
              );
            })}
          </ul>
          {!hasAnyRef ? (
            <p className="section-header__hint">
              这一期日报生成于「要点溯源」上线之前，所以还没有出处链接；点右上角「刷新数据」重新生成一次即可。
            </p>
          ) : null}
        </>
      ) : null}

      {refreshMessage ? <p className="section-header__hint">{refreshMessage}</p> : null}
    </section>
  );
}
