/** GitHub 仓库详情页类型：与 /api/github/repositories/{owner}/{repo}/{stage} 四个接口一致
 *
 * 四个阶段分开声明，前端按块渲染：概览先上屏，README / Issue 各自到货，AI 解读最后。
 */

export interface RepoRankEntry {
  period: "daily" | "weekly";
  rank: number | null;
  stars_gained: number;
  stars_per_day: number;
  growth_source: string;
  captured_at: string | null;
}

export interface RepoOverview {
  full_name: string;
  owner: string;
  repo_name: string;
  description: string;
  html_url: string;
  language: string | null;
  topics: string[];
  stars: number;
  forks: number;
  open_issues: number | null;
  watchers: number | null;
  license: string;
  homepage: string;
  created_at: string;
  pushed_at: string;
  archived: boolean;
  size_kb: number | null;
  owner_avatar: string;
  digest_date: string;
  digest_generated_at: string;
  daily: RepoRankEntry | null;
  weekly: RepoRankEntry | null;
  /** github_api = 元信息来自 GitHub；leaderboard = 只有榜单字段 */
  profile_source: "github_api" | "leaderboard";
  profile_note: string;
}

export interface RepoReadmeOutlineItem {
  level: number;
  title: string;
}

export interface RepoReadme {
  available: boolean;
  /** 空字符串 = 仓库主 README；非空 = README 里点进来的同仓库文档路径 */
  path: string;
  filename: string;
  raw_url: string;
  text: string;
  char_count: number;
  truncated: boolean;
  outline: RepoReadmeOutlineItem[];
  note: string;
}

export interface RepoIssue {
  number: number;
  title: string;
  url: string;
  comments: number;
  reactions: number;
  labels: string[];
  created_at: string;
  updated_at: string;
  author: string;
}

export interface RepoIssues {
  /** quota = GitHub API 配额用尽（未配 token 每小时 60 次） */
  state: "ok" | "empty" | "quota" | "failed";
  items: RepoIssue[];
  note: string;
  fetched_at: string | null;
}

export interface RepoTechStackItem {
  name: string;
  role: string;
}

export interface RepoIssueFocus {
  title: string;
  why: string;
}

export interface RepoInsight {
  /** llm = 模型解读；rule = 规则抽取（如实标注） */
  mode: "llm" | "rule";
  model: string;
  one_liner: string;
  what_it_does: string;
  problem_solved: string;
  tech_stack: RepoTechStackItem[];
  architecture_zh: string;
  impact_zh: string;
  who_should_use: string[];
  quick_start: string[];
  risks: string[];
  keywords: string[];
  issues_focus: RepoIssueFocus[];
  maturity_level: string;
  maturity_reason: string;
  note: string;
  generated_at: string;
}
