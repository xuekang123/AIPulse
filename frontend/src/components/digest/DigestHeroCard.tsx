/** 日报头条卡：一眼看到今天的结论（头条、总览、值得关注的前几条）与数据新鲜度 / 收录口径
 *
 * 「值得关注」这一块是日报层结论：模型模式由模型排序并逐条写「为什么值得关注」，
 * 规则模式只按重要度排序、理由只写分数/来源/时间这类可核对事实，并在标题旁标明是哪种。
 * 每条都尽量带 slug 溯源（takeaway_refs），可直接跳到站内详情页。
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
  const reasons = digest.takeaway_reasons ?? [];
  const isLlmRank = digest.takeaway_rank_mode === "llm";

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
          <div className="takeaway-list__head">
            <h3 className="takeaway-list__title">今日最值得关注</h3>
            <span className={isLlmRank ? "badge badge--summary-llm" : "badge badge--summary-excerpt"}>
              {isLlmRank ? "AI 排序 + 理由" : "规则排序（按重要度）"}
            </span>
          </div>
          <p className="takeaway-list__caption">
            以下是当天最值得看的 {digest.key_takeaways.length} 条（{isLlmRank ? "由模型比较后排序" : "按重要度分数排序"}），
            每条下面写明<strong>为什么值得关注</strong>；点右侧出处可进站内详情页看译文与解读。
          </p>
          <ul className="takeaway-list">
            {digest.key_takeaways.map((takeaway, index) => {
              const ref = refByIndex.get(index);
              return (
                <li key={`${takeaway}-${index}`} className="takeaway-list__item">
                  <span className={`takeaway-list__index${index === 0 ? " takeaway-list__index--top" : ""}`}>
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <span className="takeaway-list__body">
                    <span className="takeaway-list__text">{takeaway}</span>
                    {reasons[index] ? <span className="takeaway-list__reason">为什么重要：{reasons[index]}</span> : null}
                  </span>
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
