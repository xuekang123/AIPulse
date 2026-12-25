/** 紧凑新闻行：日报首页/侧栏用，只保留标题、公司、时间；点击进入站内详情页 */

import { Link } from "react-router-dom";

import { formatRelativeTime } from "../../lib/formatters";
import type { NewsArticle } from "../../types/news";
import type { ArticleTranslationItem } from "../../types/newsDetail";

interface NewsCompactRowProps {
  article: NewsArticle;
  index: number;
  translation?: ArticleTranslationItem;
}

export function NewsCompactRow({ article, index, translation }: NewsCompactRowProps) {
  const titleZh = translation?.title_zh ?? "";
  return (
    <Link className="news-compact-row" to={`/article/${article.id}`}>
      <span className="news-compact-row__index">{String(index).padStart(2, "0")}</span>
      <span>
        <span className="news-compact-row__title">{titleZh || article.title}</span>
        {titleZh ? <span className="news-compact-row__original">{article.title}</span> : null}
        <span className="news-compact-row__meta">
          {article.company_label} · {article.source_name}
        </span>
      </span>
      <span className="news-compact-row__meta">{formatRelativeTime(article.published_at)}</span>
    </Link>
  );
}
