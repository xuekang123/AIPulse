"""节点：抓取创始人 / 员工 / 股东访谈类内容（Google News 检索 + Hacker News 讨论）。"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.services.news.news_ingestion_service import collect_interview_news

logger = get_logger(__name__)


def fetch_interview_news_node(state: DailyDigestState) -> dict:
    items, statuses = collect_interview_news()
    ok_sources = sum(1 for status in statuses if status.status == "ok")
    return {
        "raw_news_items": items,
        "source_statuses": statuses,
        "agent_trace": [f"人物访谈：{ok_sources}/{len(statuses)} 条检索通道可用，抓到 {len(items)} 条访谈/爆料"],
    }
