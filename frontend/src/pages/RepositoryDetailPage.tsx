/** 站内仓库详情页（GitHub 项目的独立落地页）
 *
 * 和文章详情页的思路一致：不把用户送到 GitHub 就算完，而是在站内回答
 * 「这项目做了什么、用了什么技术、社区在关心什么」。
 *
 * 布局：顶部概览卡 + 下方左右两栏
 * - 左栏（自身滚动）：AI 解读（默认折叠）→ 技术栈 → 热门 Issue
 * - 右栏（卡内滚动）：README 全文
 * 每一块都有自己的 loading 与失败重试，谁先好谁先显示；页面本身不整体滚动。
 */

import { useCallback, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ErrorState } from "../components/common/ErrorState";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { ModuleLoadingPlaceholder } from "../components/common/ModuleLoadingPlaceholder";
import { RepoInsightHero } from "../components/github/detail/RepoInsightHero";
import { RepoIssuesCard } from "../components/github/detail/RepoIssuesCard";
import { RepoOverviewCard } from "../components/github/detail/RepoOverviewCard";
import { RepoReadmeCard } from "../components/github/detail/RepoReadmeCard";
import { RepoTechStackCard } from "../components/github/detail/RepoTechStackCard";
import { TopBar } from "../components/layout/TopBar";
import { useRepoDetailStages } from "../hooks/useRepoDetailStages";

export function RepositoryDetailPage() {
  const { owner = "", repo = "" } = useParams();
  const stages = useRepoDetailStages(owner, repo);
  const [insightExpanded, setInsightExpanded] = useState(false);

  const openGithub = useCallback(() => {
    window.open(stages.overview?.html_url ?? `https://github.com/${owner}/${repo}`, "_blank", "noopener");
  }, [owner, repo, stages.overview?.html_url]);

  const issuesUrl = useMemo(() => `https://github.com/${owner}/${repo}/issues`, [owner, repo]);

  return (
    <>
      <TopBar
        title="仓库详情"
        subtitle="README、技术栈、社区焦点与 AI 解读，各模块独立加载"
        actions={
          <>
            <Link className="button button--ghost" to="/github">
              ← 返回 GitHub 热榜
            </Link>
            <button type="button" className="button button--ghost" onClick={() => void stages.refreshAll()}>
              全部刷新
            </button>
          </>
        }
      />

      <main className="page page--fill repo-page">
        {stages.error ? (
          <ErrorState message={`${stages.error}`} onRetry={() => void stages.refreshAll()} />
        ) : null}

        {!stages.overview && !stages.error ? (
          <LoadingSkeleton rows={2} height={120} />
        ) : null}

        {stages.overview ? (
          <>
            <RepoOverviewCard overview={stages.overview} onOpenGithub={openGithub} />

            <div className="repo-layout">
              <div className="repo-layout__left">
                {stages.insight ? (
                  <RepoInsightHero
                    insight={stages.insight}
                    expanded={insightExpanded}
                    onToggle={() => setInsightExpanded((current) => !current)}
                    onRegenerate={() => void stages.regenerateInsight()}
                    regenerating={stages.loading.insight}
                  />
                ) : (
                  <section className="card repo-insight repo-insight--placeholder">
                    <h2 className="repo-insight__title">AI 解读</h2>
                    {stages.stageErrors.insight ? (
                      <ModuleLoadingPlaceholder
                        label={`解读没生成成功：${stages.stageErrors.insight}`}
                        rows={2}
                        height={64}
                        onRetry={() => void stages.regenerateInsight()}
                      />
                    ) : (
                      <ModuleLoadingPlaceholder
                        label={
                          stages.loading.readme || stages.loading.issues
                            ? "正在读 README 与 Issue，两块到齐后生成「做了什么 / 技术栈 / 影响范围」"
                            : "正在生成解读：做了什么事、解决什么问题、影响谁"
                        }
                        rows={2}
                        height={64}
                      />
                    )}
                  </section>
                )}

                <RepoTechStackCard
                  overview={stages.overview}
                  insight={stages.insight}
                  insightPending={!stages.insight && !stages.stageErrors.insight}
                />

                {stages.issues ? (
                  <RepoIssuesCard
                    issues={stages.issues}
                    insight={stages.insight}
                    issuesUrl={issuesUrl}
                    onReload={() => void stages.retryIssues()}
                  />
                ) : (
                  <section className="card repo-issues">
                    <h2 className="repo-issues__title">热门 Issue</h2>
                    {stages.stageErrors.issues ? (
                      <ModuleLoadingPlaceholder
                        label={stages.stageErrors.issues}
                        rows={2}
                        height={56}
                        onRetry={() => void stages.retryIssues()}
                      />
                    ) : (
                      <ModuleLoadingPlaceholder label="正在按评论数取 open Issue（可能受 GitHub 配额限制）" rows={2} height={56} />
                    )}
                  </section>
                )}
              </div>

              <div className="repo-layout__right">
                {stages.readme ? (
                  <RepoReadmeCard
                    readme={stages.readme}
                    repoFullName={stages.overview.full_name}
                    onReload={() => void stages.retryReadme()}
                    onOpenDoc={(path) => void stages.openReadmeDoc(path)}
                    onBack={() => void stages.backReadme()}
                    inSubDoc={stages.inReadmeSubDoc}
                    docPath={stages.readmePath}
                  />
                ) : (
                  <section className="card repo-readme repo-readme--placeholder">
                    <h2 className="repo-readme__title">README</h2>
                    {stages.stageErrors.readme ? (
                      <ModuleLoadingPlaceholder
                        label={stages.stageErrors.readme}
                        rows={4}
                        height={80}
                        onRetry={() => void stages.retryReadme()}
                      />
                    ) : (
                      <ModuleLoadingPlaceholder label="正在抓取 README 原文（走 raw 域名，不消耗 API 配额）" rows={4} height={80} />
                    )}
                  </section>
                )}
              </div>
            </div>
          </>
        ) : null}
      </main>
    </>
  );
}
