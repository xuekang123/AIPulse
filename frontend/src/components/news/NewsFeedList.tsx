/** 新闻列表：负责批量补译（渐进替换标题）后逐条渲染，加载/空/错误三态由页面统一处理 */

import { NewsCard } from "./NewsCard";
import { useNewsTranslations } from "../../hooks/useNewsTranslations";
import type { NewsArticle } from "../../types/news";

export function NewsFeedList({ articles }: { articles: NewsArticle[] }) {
  const { translations } = useNewsTranslations(articles.map((article) => article.id));

  return (
    <div className="news-list">
      {articles.map((article) => (
        <NewsCard key={article.id} article={article} translation={translations[article.id]} />
      ))}
    </div>
  );
}
