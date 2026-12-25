"""日报刷新管理器：全局单飞（single-flight）控制，避免定时任务与手动刷新同时跑流水线。

状态从数据库初始化，重启后 last_digest_date 不会变回 null（验收清单 D-10）。
"""

import threading
import uuid
from datetime import datetime, timezone

from app.agents.graph.daily_digest_graph import run_daily_digest_pipeline
from app.core.logging_config import get_logger
from app.services.digest.daily_digest_service import load_latest_digest

logger = get_logger(__name__)


class DigestRefreshManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.running = False
        self.run_id: str | None = None
        self.started_at: datetime | None = None
        self.finished_at: datetime | None = None
        self.last_error: str | None = None
        self.last_digest_date: str | None = None

    def _initial_last_date(self) -> str | None:
        if self.last_digest_date:
            return self.last_digest_date
        try:
            latest = load_latest_digest()
        except Exception:  # noqa: BLE001 - 库还没建好时不该阻塞启动
            return None
        return latest.digest_date.isoformat() if latest else None

    def status(self) -> dict:
        with self._lock:
            return {
                "running": self.running,
                "run_id": self.run_id,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "last_error": self.last_error,
                "last_digest_date": self._initial_last_date(),
            }

    def trigger(self, reason: str = "manual", force_github: bool = False) -> dict:
        with self._lock:
            if self.running:
                return {"started": False, "reason": "already_running", "run_id": self.run_id}
            self.running = True
            self.run_id = uuid.uuid4().hex
            self.started_at = datetime.now(timezone.utc)
            self.finished_at = None
            self.last_error = None
            run_id = self.run_id

        thread = threading.Thread(
            target=self._run_pipeline, args=(run_id, reason, force_github), daemon=True
        )
        thread.start()
        return {"started": True, "reason": reason, "run_id": run_id}

    def _run_pipeline(self, run_id: str, reason: str, force_github: bool) -> None:
        logger.info("digest refresh triggered (%s, force_github=%s)", reason, force_github)
        try:
            digest = run_daily_digest_pipeline(run_id=run_id, force_github_refresh=force_github)
            with self._lock:
                self.last_digest_date = digest.digest_date.isoformat()
        except Exception as error:  # noqa: BLE001 - 后台任务必须兜住一切异常
            logger.exception("digest refresh failed: %s", error)
            with self._lock:
                self.last_error = str(error)[:500]
        finally:
            with self._lock:
                self.running = False
                self.finished_at = datetime.now(timezone.utc)

    def is_digest_stale(self, max_age_minutes: int) -> bool:
        latest = load_latest_digest()
        if latest is None:
            return True
        age_minutes = (datetime.now(timezone.utc) - latest.generated_at).total_seconds() / 60
        return age_minutes >= max_age_minutes


refresh_manager = DigestRefreshManager()
