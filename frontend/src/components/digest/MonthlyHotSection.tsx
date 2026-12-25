/** 首页「近一个月最热」板块：左边资讯热度 Top6，右边开源最猛 Top5，底部机构 / 话题声量。
 *
 * 数据来自 /highlights/monthly，口径写死在页面文案里（重要度名次、Star 增量或上榜次数），
 * 不做模型推断；每条都能点进站内详情页，避免"看得见、进不去"。
 */

import { Link } from "react-router-dom";

import { LoadingSkeleton } from "../common/LoadingSkeleton";
import { useMonthlyHighlights } from "../../hooks/useMonthlyHighlights";
import { useNewsTranslations } from "../../hooks/useNewsTranslations";
import { formatCompactNumber, formatNumber, formatRelativeTime } from "../../lib/formatters";

export function MonthlyHotSection() {
  const { data, loading, error, reload } = useMonthlyHighlights(30);
  // 后端只回「已有缓存」的中文标题；没有缓存的英文标题在这里按列表页那套增量补译
  const missingTranslationIds = (data?.articles ?? [])
    .filter((article) => !article.title_zh)
    .map((article) => article.news_id);
  const { translations } = useNewsTranslations(missingTranslationIds);

  return (
    <section className="card monthly-hot">
      <div className="monthly-hot__head">
        <div>
          <h2 className="monthly-hot__title">近一个月最热</h2>
          <p className="monthly-hot__caption">
            {data ? data.summary : "按近 30 天重要度与 Star 快照统计本月最值得回看的内容"}
          </p>
        </div>
        <span className="badge">窗口 {data?.window_days ?? 30} 天</span>
      </div>

      {loading && !data ? (
        <div className="monthly-hot__loading">
          <LoadingSkeleton rows={3} height={64} />
        </div>
      ) : null}

      {error && !data ? (
        <div className="monthly-hot__error">
          月度数据加载失败：{error}
          <button type="button" className="link-button" onClick={reload}>
            重试
          </button>
        </div>
      ) : null}

      {data ? (
        <>
          <div className="monthly-hot__grid">
            <div className="monthly-hot__column">
              <h3 className="monthly-hot__column-title">
                资讯热度 Top {data.articles.length}
                <span className="monthly-hot__column-hint">按重要度分数，同一事件的重复报道已合并</span>
              </h3>
              {data.articles.length === 0 ? (
                <p className="monthly-hot__note">近 {data.window_days} 天还没有收录条目。</p>
              ) : (
                <ol className="monthly-hot__article-list">
                  {data.articles.map((article) => (
                    <li key={article.news_id} className="monthly-hot__article">
                      <span className="monthly-hot__rank">{String(article.rank).padStart(2, "0")}</span>
                      <div className="monthly-hot__article-body">
                        <Link className="monthly-hot__article-title" to={`/article/${article.news_id}`}>
                          {article.title_zh || translations[article.news_id]?.title_zh || article.title}
                        </Link>
                        <p className="monthly-hot__article-meta">
                          {article.reason} · {formatRelativeTime(article.published_at)}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              )}
            </div>

            <div className="monthly-hot__column">
              <h3 className="monthly-hot__column-title">
                开源最猛 Top {data.repositories.length}
                <span className="monthly-hot__column-hint">
                  {data.repositories[0]?.basis === "board_appearance" ? "按日榜上榜天数" : "按窗口内 Star 增量"}
                </span>
              </h3>
              {data.repo_note ? <p className="monthly-hot__note">{data.repo_note}</p> : null}
              {data.repositories.length === 0 ? null : (
                <ul className="monthly-hot__repo-list">
                  {data.repositories.map((repo) => (
                    <li key={repo.full_name} className="monthly-hot__repo">
                      <span className="monthly-hot__rank">{String(repo.rank).padStart(2, "0")}</span>
                      <div className="monthly-hot__repo-body">
                        <Link className="monthly-hot__repo-name" to={`/github/${repo.full_name}`}>
                          {repo.full_name}
                        </Link>
                        <p className="monthly-hot__repo-desc">{repo.description || "仓库未填写简介"}</p>
                        <p className="monthly-hot__repo-meta">
                          <span className="monthly-hot__chip">
                            {repo.basis === "board_appearance"
                              ? `上榜 ${repo.appearances} 次`
                              : `+${formatNumber(repo.gained)} star`}
                          </span>
                          <span className="monthly-hot__chip">{repo.language || "语言未知"}</span>
                          <span className="monthly-hot__chip">共 {formatCompactNumber(repo.stars)} star</span>
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <div className="monthly-hot__voices">
            <div className="monthly-hot__voice-group">
              <span className="monthly-hot__voice-label">本月声量</span>
              {data.top_companies.map((company) => (
                <span key={company.key} className="monthly-hot__voice-chip">
                  {company.label}
                  <strong>{company.count}</strong>
                </span>
              ))}
            </div>
            <div className="monthly-hot__voice-group">
              <span className="monthly-hot__voice-label">话题分布</span>
              {data.top_categories.map((category) => (
                <span key={category.key} className="monthly-hot__voice-chip">
                  {category.label}
                  <strong>{category.count}</strong>
                </span>
              ))}
            </div>
          </div>
        </>
      ) : null}
    </section>
  );
}
