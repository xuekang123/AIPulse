/** 仓库详情页四个阶段接口调用：概览 / README / Issue / 项目解读
 *
 * 与文章详情页保持一致的做法：一个模块一个请求，避免一个聚合接口拖住整页。
 * refresh=true 只让对应模块跳过缓存并重算。
 */

import type {
  RepoInsight,
  RepoIssues,
  RepoOverview,
  RepoReadme,
} from "../types/githubRepoDetail";
import { buildQueryString, requestJson } from "./httpClient";

function stageUrl(owner: string, repo: string, stage: string, refresh: boolean): string {
  const query = buildQueryString({ refresh: refresh ? true : undefined });
  return `/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/${stage}${query}`;
}

export function fetchRepoOverview(owner: string, repo: string, refresh = false): Promise<RepoOverview> {
  return requestJson<RepoOverview>(stageUrl(owner, repo, "overview", refresh));
}

export function fetchRepoReadme(owner: string, repo: string, refresh = false): Promise<RepoReadme> {
  return requestJson<RepoReadme>(stageUrl(owner, repo, "readme", refresh));
}

export function fetchRepoIssues(owner: string, repo: string, refresh = false): Promise<RepoIssues> {
  return requestJson<RepoIssues>(stageUrl(owner, repo, "issues", refresh));
}

export function fetchRepoInsight(owner: string, repo: string, refresh = false): Promise<RepoInsight> {
  return requestJson<RepoInsight>(stageUrl(owner, repo, "insight", refresh));
}
