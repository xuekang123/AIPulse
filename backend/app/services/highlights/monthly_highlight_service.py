"""首页「近一个月最热」板块的数据组装。

口径（页面会原样标注，避免夸大）：
- 资讯侧：近 30 天入库条目里按 ``importance_score`` 降序取前 N，名次即热度名次；
- 开源侧：近 30 天 Star 快照里「最新 - 最早」差值最高的仓库（至少两次快照才算）；
- 机构/分类：近 30 天条目数 Top5，回答「这个月谁最刷屏」。

这里不做模型推断：所有文案都由真实数字拼出来，模型只负责单篇文章的解读。
"""

from datetime import datetime, timezone

from app.api.schemas.monthly_highlight_schemas import (
    MonthlyHighlightArticle,
    MonthlyHighlightCount,
    MonthlyHighlightOut,
    MonthlyHighlightRepo,
)
from app.domain.registry.ai_company_catalog import get_company_profile
from app.domain.registry.news_category_catalog import get_category_profile
from app.repositories.github_leaderboard_snapshot_repository import list_board_appearances
from app.repositories.github_star_snapshot_repository import list_monthly_heat
from app.repositories.news_article_repository import (
    count_articles_in_days,
    count_by_dimension_in_days,
    list_top_articles,
)
from app.services.news.title_dedupe_service import pick_unique_articles
from app.services.translation.translation_service import get_translation

WINDOW_DAYS = 30
ARTICLE_LIMIT = 6
REPO_LIMIT = 5

SOURCE_KIND_LABELS = {
    "official_blog": "官方一手",
    "news_media": "科技媒体",
    "interview": "人物访谈",
    "research": "研究论文",
    "community": "社区讨论",
    "social": "社交平台",
}


def _age_text(published_at: datetime) -> str:
    moment = published_at if published_at.tzinfo else published_at.replace(tzinfo=timezone.utc)
    hours = (datetime.now(timezone.utc) - moment).total_seconds() / 3600
    if hours < 24:
        return f"{max(int(hours), 1)} 小时前"
    days = int(hours // 24)
    return f"{days} 天前" if days < 7 else f"{days // 7} 周前"


def _cached_title_zh(news_id: str) -> str:
    """只读翻译缓存，绝不在首页加载时现翻（否则 6 条一起等模型，页面又慢又贵）。"""
    try:
        cached = get_translation(news_id)
    except Exception:  # noqa: BLE001 - 缓存读失败就当没有译文
        return ""
    if cached and not cached.is_empty:
        return cached.title_zh
    return ""


def _build_articles(window_days: int) -> list[MonthlyHighlightArticle]:
    """从重要度前 48 条里挑出互不重复的 6 条：同一事件的重复报道只保留最高分那条。"""
    candidates = list_top_articles(window_days, ARTICLE_LIMIT * 8)
    picked = pick_unique_articles(candidates, ARTICLE_LIMIT)
    items: list[MonthlyHighlightArticle] = []
    for rank, article in enumerate(picked, start=1):
        company = get_company_profile(article.company_key).display_name
        category = get_category_profile(article.category).label
        items.append(
            MonthlyHighlightArticle(
                rank=rank,
                news_id=article.id,
                title=article.title,
                title_zh=_cached_title_zh(article.id),
                company_label=company,
                company_key=article.company_key,
                category_label=category,
                source_name=article.source_name,
                source_kind_label=SOURCE_KIND_LABELS.get(str(article.source_kind), "其他来源"),
                importance_score=article.importance_score,
                published_at=article.published_at,
                reason=(
                    f"近 {window_days} 天重要度第 {rank}（{article.importance_score} 分）"
                    f"· {company}/{category} · {SOURCE_KIND_LABELS.get(str(article.source_kind), '其他来源')}"
                    f" · {_age_text(article.published_at)}"
                ),
            )
        )
    return items


def _build_repositories(window_days: int) -> tuple[list[MonthlyHighlightRepo], str]:
    """优先 Star 增量榜；快照不足两天时退回「日榜上榜次数」榜，并如实说明口径。"""
    rows = list_monthly_heat(window_days, REPO_LIMIT)
    if rows:
        repositories = [
            MonthlyHighlightRepo(
                rank=index,
                full_name=row["full_name"],
                stars=row["stars"],
                gained=row["gained"],
                basis="star_gain",
                language=row["language"],
                description=row["description"],
                html_url=row["html_url"],
            )
            for index, row in enumerate(rows, start=1)
        ]
        return repositories, ""

    appearances = list_board_appearances(window_days, REPO_LIMIT)
    if appearances:
        repositories = [
            MonthlyHighlightRepo(
                rank=index,
                full_name=row["full_name"],
                stars=row["stars"],
                gained=0,
                appearances=row["appearances"],
                basis="board_appearance",
                language=row["language"],
                description=row["description"],
                html_url=row["html_url"],
            )
            for index, row in enumerate(appearances, start=1)
        ]
        note = (
            f"近 {window_days} 天 Star 快照还没攒够同一仓库两次以上，这里先按「出现在日榜的天数」排序；"
            "快照积累后会自动切回 Star 增量口径"
        )
        return repositories, note

    note = f"近 {window_days} 天既没有足量 Star 快照也没有榜单快照，开源榜暂空（先刷新一次日报）"
    return [], note


def _build_counts(column: str, label_of) -> list[MonthlyHighlightCount]:
    return [
        MonthlyHighlightCount(key=key, label=label_of(key), count=count)
        for key, count in count_by_dimension_in_days(column, WINDOW_DAYS, 5)
    ]


def build_monthly_highlights(window_days: int = WINDOW_DAYS) -> MonthlyHighlightOut:
    total_articles = count_articles_in_days(window_days)
    articles = _build_articles(window_days)
    repositories, repo_note = _build_repositories(window_days)
    top_companies = _build_counts("company_key", lambda key: get_company_profile(key).display_name)
    top_categories = _build_counts("category", lambda key: get_category_profile(key).label)

    summary_parts = [f"近 {window_days} 天共收录 {total_articles} 条 AI 动态"]
    if top_companies:
        summary_parts.append(f"声量最高的是 {top_companies[0].label}（{top_companies[0].count} 条）")
    if top_categories:
        summary_parts.append(f"最集中的话题是 {top_categories[0].label}（{top_categories[0].count} 条）")
    if repositories:
        leader = repositories[0]
        if leader.basis == "star_gain":
            summary_parts.append(f"开源侧 {leader.full_name} 一个月涨星最多（+{leader.gained}）")
        else:
            summary_parts.append(
                f"开源侧 {leader.full_name} 出现在日榜的次数最多（{leader.appearances} 次，Star 快照尚在积累）"
            )
    summary = "，".join(summary_parts) + "。"

    return MonthlyHighlightOut(
        window_days=window_days,
        generated_at=datetime.now(timezone.utc),
        total_articles=total_articles,
        articles=articles,
        repositories=repositories,
        top_companies=top_companies,
        top_categories=top_categories,
        summary=summary,
        repo_note=repo_note,
    )
