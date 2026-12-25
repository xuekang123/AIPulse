"""节点：汇总统计、生成头条与要点、落库成当天日报。"""

from app.agents.state.daily_digest_state import DailyDigestState
from app.core.logging_config import get_logger
from app.services.digest.daily_digest_service import assemble_digest

logger = get_logger(__name__)


def compose_daily_digest_node(state: DailyDigestState) -> dict:
    digest = assemble_digest(
        news=state.get("news_articles", []),
        github_daily=state.get("github_daily", []),
        github_weekly=state.get("github_weekly", []),
        source_statuses=state.get("source_statuses", []),
        agent_trace=state.get("agent_trace", []),
        summary_mode=state.get("summary_mode", "excerpt"),
        summary_llm_count=state.get("summary_llm_count", 0),
    )
    trace = f"汇总成稿：头条「{digest.headline}」，叙述模型 {digest.llm_model}"
    logger.info("digest composed: %s", digest.headline)
    return {"digest": digest, "agent_trace": [trace]}
