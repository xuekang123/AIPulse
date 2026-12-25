"""节点：抓 GitHub 今日 / 本周涨星榜，顺带记录 star 快照并清理过期快照。

默认复用当日已冻结的榜单（同日多次刷新不会让排名跳变）；
只有显式 force_refresh（API 的 ?refresh=1）才重新抓取。
"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.core.settings import get_settings
from app.services.github.github_trending_service import cleanup_old_snapshots, collect_github_leaderboards

logger = get_logger(__name__)


def fetch_github_leaderboards_node(state: DailyDigestState) -> dict:
    force_refresh = bool(state.get("force_github_refresh", False))
    daily, weekly, statuses = collect_github_leaderboards(force_refresh=force_refresh)
    settings = get_settings()
    removed = cleanup_old_snapshots(settings.github_snapshot_retention_days)

    daily_leader = daily[0].full_name if daily else "无数据"
    weekly_leader = weekly[0].full_name if weekly else "无数据"
    mode = "重新抓取" if force_refresh else "当日冻结口径"
    trace = (
        f"GitHub 榜单（{mode}）：今日 {len(daily)} 个 / 本周 {len(weekly)} 个仓库，"
        f"日榜冠军 {daily_leader}，周榜冠军 {weekly_leader}；清理过期快照 {removed} 条"
    )
    return {
        "github_daily": daily,
        "github_weekly": weekly,
        "source_statuses": statuses,
        "agent_trace": [trace],
    }
