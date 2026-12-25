/** 站内仓库详情页：左侧仓库速览，右侧 GitHub 原页（GitHub 禁止内嵌，固定走降级提示） */

import { useCallback } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchRepositoryDetail } from "../api/githubApi";
import { ErrorState } from "../components/common/ErrorState";
import { LoadingSkeleton } from "../components/common/LoadingSkeleton";
import { DetailSplitLayout } from "../components/detail/DetailSplitLayout";
import { OriginalEmbedPanel } from "../components/detail/OriginalEmbedPanel";
import { RepositorySummaryPanel } from "../components/detail/RepositorySummaryPanel";
import { TopBar } from "../components/layout/TopBar";
import { useAsyncResource } from "../hooks/useAsyncResource";
import type { GithubRepository } from "../types/github";

export function RepositoryDetailPage() {
  const { owner = "", repo = "" } = useParams();
  const loader = useCallback(() => fetchRepositoryDetail(owner, repo), [owner, repo]);
  const { data, loading, error, reload } = useAsyncResource<GithubRepository>(loader, [owner, repo]);

  return (
    <>
      <TopBar
        title="仓库详情"
        subtitle="榜单口径与仓库信息；原站页面在新窗口打开"
        actions={
          <Link className="button button--ghost" to="/github">
            ← 返回 GitHub 热榜
          </Link>
        }
      />

      <main className="page page--fill">
        {loading && !data ? <LoadingSkeleton rows={2} height={140} /> : null}
        {error ? (
          <ErrorState
            message={`${error}。仓库详情只在最新榜单范围内可查，掉榜后会 404。`}
            onRetry={reload}
          />
        ) : null}

        {data ? (
          <DetailSplitLayout
            fill
            analysis={
              <section className="card detail-card" data-scroll-root="">
                <RepositorySummaryPanel repository={data} />
              </section>
            }
            source={
              <OriginalEmbedPanel
                url={data.html_url}
                kind="github"
                provider="GitHub"
                canEmbed={false}
                note="GitHub 通过 X-Frame-Options: deny 禁止站点被 iframe 嵌入，这是平台策略，因此这里固定提供「在新窗口打开」。"
              />
            }
          />
        ) : null}
      </main>
    </>
  );
}
