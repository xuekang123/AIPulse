"""节点：抓取各实验室官方博客与官方公告（含公司档案派生的官方订阅，一手信息优先级最高）。"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.services.news.news_ingestion_service import collect_official_news

logger = get_logger(__name__)


def fetch_official_news_node(state: DailyDigestState) -> dict:
    items, statuses = collect_official_news()
    ok_sources = sum(1 for status in statuses if status.status == "ok")
    trace = f"官方一手：{ok_sources}/{len(statuses)} 个订阅源可用，抓到 {len(items)} 条官方发布"
    if not statuses:
        trace = "官方一手：本次没有任何可用订阅源"
    return {
        "raw_news_items": items,
        "source_statuses": statuses,
        "agent_trace": [trace],
    }
