"""节点：按公司做定向检索（Hacker News / 可选 Google News），补齐官方 RSS 不可达的大厂动态。"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.services.news.news_ingestion_service import collect_community_news

logger = get_logger(__name__)


def fetch_community_news_node(state: DailyDigestState) -> dict:
    items, statuses = collect_community_news()
    ok_sources = sum(1 for status in statuses if status.status == "ok")
    return {
        "raw_news_items": items,
        "source_statuses": statuses,
        "agent_trace": [
            f"公司定向检索：{ok_sources}/{len(statuses)} 条检索通道可用，补到 {len(items)} 条大厂动态"
        ],
    }
