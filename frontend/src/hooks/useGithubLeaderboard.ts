/** GitHub 榜单 Hook：按日 / 周切换拉取 */

import { fetchLeaderboard } from "../api/githubApi";
import type { GithubLeaderboard, TrendingPeriod } from "../types/github";
import { useAsyncResource } from "./useAsyncResource";

export function useGithubLeaderboard(period: TrendingPeriod) {
  return useAsyncResource<GithubLeaderboard>(() => fetchLeaderboard(period, 20), [period], {
    keepPreviousData: true,
  });
}
