"""FastAPI 应用入口：装配路由、CORS、SQLite 初始化与后台定时刷新。

启动：cd backend && uvicorn app.main:app --reload --port 8000
接口文档：http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routers import (
    catalog_router,
    digest_router,
    github_repo_detail_router,
    github_router,
    health_router,
    monthly_highlight_router,
    news_detail_stage_router,
    news_router,
    settings_router,
)
from app.core.llm_config_store import apply_saved_config_to_settings
from app.core.logging_config import configure_logging, get_logger
from app.core.settings import REPO_DIR, get_settings
from app.repositories.sqlite_database import initialize_database
from app.services.digest.digest_refresh_manager import refresh_manager
from app.workers.daily_digest_scheduler import DailyDigestScheduler

settings = get_settings()
logger = get_logger(__name__)
FRONTEND_DIST_DIR = REPO_DIR / "frontend" / "dist"


class SpaStaticFiles(StaticFiles):
    """前端是单页应用：未命中的前端路由回落到 index.html，静态资源缺失仍然返回 404。"""

    async def get_response(self, path: str, scope):  # type: ignore[override]
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as error:
            last_segment = path.rsplit("/", 1)[-1]
            if error.status_code == 404 and "." not in last_segment:
                return FileResponse(self.directory / "index.html")
            raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    initialize_database()
    # 界面上保存的模型配置优先于 .env；启动时套用一次，避免「改了要重启才生效」的困惑
    apply_saved_config_to_settings()
    scheduler: DailyDigestScheduler | None = None
    if settings.scheduler_enabled:
        scheduler = DailyDigestScheduler(refresh_manager, settings.digest_refresh_interval_minutes)
        await scheduler.start()
    logger.info("%s v%s ready on %s", settings.app_name, settings.app_version, settings.api_prefix)
    yield
    if scheduler is not None:
        await scheduler.stop()


def _mount_head_routes(app: FastAPI) -> None:
    """为所有 GET 只读接口补一条 HEAD 路由。

    FastAPI 的 APIRoute 不会像 Starlette 原生 Route 那样自动把 HEAD 绑到 GET 上，
    结果 HEAD /api/health 会落到「/api 未匹配」兜底并返回 404（验收清单 D-13）。
    """
    head_routes = []
    for route in list(app.router.routes):
        if isinstance(route, APIRoute) and "GET" in route.methods and "HEAD" not in route.methods:
            head_routes.append(
                APIRoute(
                    path=route.path,
                    endpoint=route.endpoint,
                    response_model=route.response_model,
                    status_code=route.status_code,
                    tags=route.tags,
                    dependencies=route.dependencies,
                    summary=route.summary,
                    description=route.description,
                    methods=["HEAD"],
                    include_in_schema=False,
                )
            )
    app.router.routes.extend(head_routes)


def create_app() -> FastAPI:
    """应用工厂：便于测试里用 TestClient 装配一份独立实例。"""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI 每日进展 + GitHub 涨星榜聚合 Agent（LangGraph 编排 / FastAPI 提供服务）",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_router = APIRouter(prefix=settings.api_prefix)
    api_router.include_router(health_router.router)
    api_router.include_router(catalog_router.router)
    api_router.include_router(news_router.router)
    # 分阶段详情接口（overview / source / translation / content / insight）要在 news_router 之前匹配？
    # 不需要：两者路径段数不同（3 段 vs 2 段），不存在抢占；顺序只影响 OpenAPI 展示
    api_router.include_router(news_detail_stage_router.router)
    # 仓库详情的四个阶段接口（overview / readme / issues / insight）比榜单路由多一段路径，
    # 两者不会互相抢占；先注册阶段路由，OpenAPI 里也更好找
    api_router.include_router(github_repo_detail_router.router)
    api_router.include_router(github_router.router)
    api_router.include_router(digest_router.router)
    # 首页「近一个月最热」：路径 /highlights/monthly，与 /digest 并列，不冲突
    api_router.include_router(monthly_highlight_router.router)
    api_router.include_router(settings_router.router)
    app.include_router(api_router)
    _mount_head_routes(app)

    @app.api_route("/api", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    @app.api_route(
        "/api/{rest:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False
    )
    def api_not_found(rest: str = "") -> None:
        """未匹配的 /api 路径必须返回 JSON 404，不能回落到 index.html（验收清单 D-13）。"""
        raise HTTPException(status_code=404, detail=f"接口不存在：/api/{rest}")

    if FRONTEND_DIST_DIR.exists():
        # 生产模式：前端 build 产物由同一个服务托管，避免额外的 Nginx 配置
        app.mount("/", SpaStaticFiles(directory=FRONTEND_DIST_DIR, html=True), name="frontend")
    else:

        @app.get("/", tags=["system"])
        def read_root() -> dict:
            return {
                "service": settings.app_name,
                "version": settings.app_version,
                "api_prefix": settings.api_prefix,
                "docs": "/docs",
                "hint": "前端开发模式请访问 http://127.0.0.1:5173",
            }

    return app


app = create_app()
