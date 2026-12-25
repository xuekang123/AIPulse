"""后台定时刷新：服务启动后按配置间隔自动更新日报，关闭时干净退出。"""

import asyncio

from app.core.logging_config import get_logger
from app.services.digest.digest_refresh_manager import DigestRefreshManager

logger = get_logger(__name__)

_CHECK_INTERVAL_SECONDS = 300


class DailyDigestScheduler:
    def __init__(self, manager: DigestRefreshManager, interval_minutes: int) -> None:
        self._manager = manager
        self._interval_minutes = interval_minutes
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop(), name="daily-digest-scheduler")
            logger.info("scheduler started (interval=%s min)", self._interval_minutes)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
            logger.info("scheduler stopped")

    async def _loop(self) -> None:
        await asyncio.sleep(5)
        while True:
            try:
                if self._manager.is_digest_stale(self._interval_minutes):
                    await asyncio.to_thread(self._manager.trigger, "scheduler")
            except Exception as error:  # noqa: BLE001 - 定时循环不能因单次异常退出
                logger.warning("scheduler tick failed: %s", error)
            await asyncio.sleep(_CHECK_INTERVAL_SECONDS)
