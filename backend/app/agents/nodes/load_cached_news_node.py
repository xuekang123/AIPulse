"""节点（降级分支）：全部源都失败时，复用上一份日报的新闻快照，保证看板不空白。"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.services.digest.daily_digest_service import load_latest_digest

logger = get_logger(__name__)


def load_cached_news_node(state: DailyDigestState) -> dict:
    previous = load_latest_digest()
    if previous is None:
        return {
            "news_articles": [],
            "agent_trace": ["降级：本次抓取为空，且本地没有历史日报可复用"],
        }

    cached_articles = [
        article.model_copy(update={"is_stale_snapshot": True}) for article in previous.news[:60]
    ]
    return {
        "news_articles": cached_articles,
        "agent_trace": [
            f"降级：本次抓取为空，已复用 {previous.digest_date} 的 {len(cached_articles)} 条新闻快照（已标记为快照数据）"
        ],
        "summary_mode": previous.summary_mode,
        "summary_llm_count": previous.summary_llm_count,
    }
