/** GitHub 榜单接口调用 */

import type { GithubLeaderboard, GithubRepository, TrendingPeriod } from "../types/github";
import { buildQueryString, requestJson } from "./httpClient";

export function fetchLeaderboard(period: TrendingPeriod, limit = 20): Promise<GithubLeaderboard> {
  const query = buildQueryString({ period, limit });
  return requestJson<GithubLeaderboard>(`/github/leaderboard${query}`);
}

/** 仓库详情（站内 /github/:owner/:repo 页用）：从最新榜单里找，掉榜即 404 */
export function fetchRepositoryDetail(owner: string, repo: string): Promise<GithubRepository> {
  return requestJson<GithubRepository>(`/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}`);
}
