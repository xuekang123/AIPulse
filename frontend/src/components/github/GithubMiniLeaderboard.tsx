/** 榜单迷你列表：日报首页用，只保留前三之外的紧凑展示 */

import { Link } from "react-router-dom";

import { formatCompactNumber, formatNumber } from "../../lib/formatters";
import type { GithubRepository } from "../../types/github";

export function GithubMiniLeaderboard({ repositories, limit = 5 }: { repositories: GithubRepository[]; limit?: number }) {
  return (
    <ol style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {repositories.slice(0, limit).map((repository, index) => (
        <li key={repository.full_name} style={{ display: "grid", gridTemplateColumns: "20px 1fr auto", gap: 10, alignItems: "baseline" }}>
          <span className="leaderboard__rank">{index + 1}</span>
          <span style={{ minWidth: 0 }}>
            <Link
              to={`/github/${repository.owner}/${repository.repo_name}`}
              style={{ fontSize: 13, fontWeight: 600, display: "block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            >
              {repository.full_name}
            </Link>
            <span className="news-compact-row__meta">
              {repository.language ?? "未标注"} · 总星 {formatCompactNumber(repository.stars)}
            </span>
          </span>
          <span className="gain">+{formatNumber(repository.stars_gained)}</span>
        </li>
      ))}
    </ol>
  );
}
