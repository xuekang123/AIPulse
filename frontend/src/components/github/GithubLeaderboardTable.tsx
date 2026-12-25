/** 涨星排行榜：桌面为表格，≤720px 由 CSS 自动切成卡片式信息流 */

import { Link } from "react-router-dom";

import { GROWTH_SOURCE_LABELS, PERIOD_LABELS } from "../../lib/labels";
import { formatCompactNumber, formatNumber } from "../../lib/formatters";
import type { GithubRepository, TrendingPeriod } from "../../types/github";

interface GithubLeaderboardTableProps {
  repositories: GithubRepository[];
  period: TrendingPeriod;
}

export function GithubLeaderboardTable({ repositories, period }: GithubLeaderboardTableProps) {
  return (
    <div className="table-wrap">
      <table className="leaderboard">
        <thead>
          <tr>
            <th style={{ width: 48 }}>排名</th>
            <th>仓库</th>
            <th style={{ width: 110 }}>语言</th>
            <th style={{ width: 96 }}>总星</th>
            <th style={{ width: 110 }}>{PERIOD_LABELS[period]}</th>
            <th style={{ width: 88 }}>日均</th>
            <th style={{ width: 120 }}>数据来源</th>
          </tr>
        </thead>
        <tbody>
          {repositories.map((repository) => (
            <tr key={repository.full_name}>
              <td className="leaderboard__rank">{repository.rank ?? "—"}</td>
              <td>
                <div className="leaderboard__repo">
                  <Link className="leaderboard__repo-name" to={`/github/${repository.owner}/${repository.repo_name}`}>
                    {repository.full_name}
                  </Link>
                  <span className="leaderboard__repo-desc">{repository.description || "暂无项目简介"}</span>
                </div>
              </td>
              <td>
                <span className="language-pill">
                  <span className="dot" style={{ background: "#7c8db5" }} />
                  {repository.language ?? "未标注"}
                </span>
              </td>
              <td>{formatCompactNumber(repository.stars)}</td>
              <td className="gain">+{formatNumber(repository.stars_gained)}</td>
              <td>{formatNumber(repository.stars_per_day)}</td>
              <td>
                <span className="badge badge--outline">{GROWTH_SOURCE_LABELS[repository.growth_source]}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
