"""健康检查：给前端/运维确认服务、数据库、模型与定时任务状态。

注意：不返回数据库绝对路径（验收清单 D-14），只给文件名。
"""

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.settings import get_settings
from app.repositories.news_article_repository import count_total_articles
from app.services.digest.daily_digest_service import load_latest_digest
from app.services.digest.digest_refresh_manager import refresh_manager
from app.tools.google_news_probe_tool import google_news_status
from app.tools.llm_completion_tool import llm_status_dict

router = APIRouter(tags=["system"])


@router.get("/health")
def read_health() -> dict:
    settings = get_settings()
    latest = load_latest_digest()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "server_time": datetime.now(timezone.utc).isoformat(),
        "database_file": settings.sqlite_path.name,
        "news_total": count_total_articles(),
        **llm_status_dict(),
        **google_news_status(),
        "scheduler_enabled": settings.scheduler_enabled,
        "refresh_running": refresh_manager.status()["running"],
        "latest_digest_date": latest.digest_date.isoformat() if latest else None,
        "latest_digest_generated_at": latest.generated_at.isoformat() if latest else None,
        "news_window_hours": settings.news_lookback_hours,
        "interview_window_hours": settings.interview_lookback_hours,
        "official_window_hours": settings.official_lookback_hours,
    }
