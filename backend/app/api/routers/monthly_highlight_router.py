"""月度高光接口：首页「近一个月最热」板块一次取齐资讯热度榜与开源 Star 增量榜。"""

from fastapi import APIRouter, Query

from app.api.schemas.monthly_highlight_schemas import MonthlyHighlightOut
from app.services.highlights.monthly_highlight_service import WINDOW_DAYS, build_monthly_highlights

router = APIRouter(prefix="/highlights", tags=["highlights"])


@router.get("/monthly", response_model=MonthlyHighlightOut)
def read_monthly_highlights(
    days: int = Query(WINDOW_DAYS, ge=7, le=90, description="统计窗口天数，默认 30 天"),
) -> MonthlyHighlightOut:
    return build_monthly_highlights(days)
