"""日报接口：读取最新/指定日期日报、触发刷新、查询刷新状态与可用日期。"""

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.api.mappers.digest_mapper import to_daily_digest_out
from app.api.schemas.common_schemas import ApiMessage
from app.api.schemas.digest_schemas import DailyDigestOut, DigestDateListOut, RefreshStatusOut
from app.services.digest.daily_digest_service import list_available_dates, load_digest_by_date, load_latest_digest
from app.services.digest.digest_refresh_manager import refresh_manager

router = APIRouter(prefix="/digest", tags=["digest"])


@router.get("/latest", response_model=DailyDigestOut)
def read_latest_digest() -> DailyDigestOut:
    digest = load_latest_digest()
    if digest is None:
        raise HTTPException(status_code=404, detail="还没有日报数据，请先调用 POST /api/digest/refresh 触发一次生成")
    return to_daily_digest_out(digest)


@router.get("/dates", response_model=DigestDateListOut)
def read_digest_dates() -> DigestDateListOut:
    return DigestDateListOut(dates=list_available_dates())


@router.get("/refresh-status", response_model=RefreshStatusOut)
def read_refresh_status() -> RefreshStatusOut:
    return RefreshStatusOut(**refresh_manager.status())


@router.post("/refresh", response_model=ApiMessage)
def trigger_refresh(
    force_github: bool = Query(default=False, description="true 时忽略当日冻结的 GitHub 榜单，重新抓取"),
) -> ApiMessage:
    result = refresh_manager.trigger(reason="api", force_github=force_github)
    if not result["started"]:
        return ApiMessage(message=f"已有刷新任务在运行（run_id={result['run_id']}），请稍后查看结果")
    return ApiMessage(message=f"已开始刷新（run_id={result['run_id']}），新闻抓取与打分通常需要 15~60 秒")


@router.get("/{digest_date}", response_model=DailyDigestOut)
def read_digest_by_date(digest_date: date) -> DailyDigestOut:
    digest = load_digest_by_date(digest_date)
    if digest is None:
        raise HTTPException(status_code=404, detail=f"没有 {digest_date} 的日报")
    return to_daily_digest_out(digest)
