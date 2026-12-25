"""节点：抓取科技媒体与中文媒体的 AI 频道，补齐官方口径之外的解读与快讯。"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.services.news.news_ingestion_service import collect_media_news

logger = get_logger(__name__)


def fetch_media_news_node(state: DailyDigestState) -> dict:
    items, statuses = collect_media_news()
    ok_sources = sum(1 for status in statuses if status.status == "ok")
    return {
        "raw_news_items": items,
        "source_statuses": statuses,
        "agent_trace": [f"科技媒体：{ok_sources}/{len(statuses)} 个源可用，抓到 {len(items)} 条报道"],
    }
