/** GitHub 榜单类型：与后端 /api/github/leaderboard 响应一致 */

export type TrendingPeriod = "daily" | "weekly";

export type GrowthSource = "snapshot" | "estimate" | "trending_page";

export interface GithubRepository {
  full_name: string;
  owner: string;
  repo_name: string;
  description: string;
  html_url: string;
  language: string | null;
  stars: number;
  forks: number;
  stars_gained: number;
  stars_per_day: number;
  growth_source: GrowthSource;
  topics: string[];
  period: TrendingPeriod;
  rank: number | null;
}

export interface GithubLeaderboard {
  period: TrendingPeriod;
  captured_at: string;
  items: GithubRepository[];
  language_distribution: Record<string, number>;
}
