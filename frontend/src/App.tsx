/** 应用外壳：侧边导航 + 路由。页面各自渲染 TopBar 与内容区，便于后续拆分移动端布局 */

import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { SidebarNav } from "./components/layout/SidebarNav";
import { CatalogProvider } from "./context/CatalogContext";
import { DailyDigestPage } from "./pages/DailyDigestPage";
import { AiNewsPage } from "./pages/AiNewsPage";
import { ArticleDetailPage } from "./pages/ArticleDetailPage";
import { GithubTrendingPage } from "./pages/GithubTrendingPage";
import { RepositoryDetailPage } from "./pages/RepositoryDetailPage";
import { DataSourcesPage } from "./pages/DataSourcesPage";

export default function App() {
  return (
    <CatalogProvider>
      <BrowserRouter>
        <div className="app-shell">
          <SidebarNav />
          <div className="main">
            <Routes>
              <Route path="/" element={<DailyDigestPage />} />
              <Route path="/news" element={<AiNewsPage />} />
              <Route path="/article/:articleId" element={<ArticleDetailPage />} />
              <Route path="/github" element={<GithubTrendingPage />} />
              <Route path="/github/:owner/:repo" element={<RepositoryDetailPage />} />
              <Route path="/sources" element={<DataSourcesPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </div>
        </div>
      </BrowserRouter>
    </CatalogProvider>
  );
}
