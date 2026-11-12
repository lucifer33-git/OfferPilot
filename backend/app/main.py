"""应用入口：装配中间件、异常处理与路由。

在 backend 目录下运行：

    uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import setup_logging
from app.core.rate_limit import ensure_single_process
from app.db.session import SessionLocal, dispose_db, init_db
from app.routers import (
    admin,
    agent,
    ai,
    assistant,
    auth,
    changelog,
    community,
    dashboard,
    feedback,
    health,
    jobs,
    learning,
    messages,
    meta,
    moderation_admin,
    platform_ai_admin,
    reports,
    resume_templates,
    resumes,
    study_plans,
    team,
    tech_frontier,
    users,
)
from app.services import admin as admin_service
from app.services import agent_knowledge as agent_knowledge_service
from app.services import resume as resume_service
from app.services import study_plan as study_plan_service
from app.utils.context import set_request_id

# 日志必须在应用创建前初始化：启动期错误也要落文件并带统一格式
setup_logging()

logger = logging.getLogger("app.main")

AUTH_PATH_PREFIX = f"{settings.api_v1_prefix}/auth"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # 启动期配置自检：生产禁止 SQLite、禁止空 CORS 白名单等，缺失即拒绝启动
    settings.validate_runtime()
    # 公测阶段强制单 worker：限流/SQLite 写锁都依赖单进程，多 worker 直接拒绝启动
    ensure_single_process()
    # 生产库结构只由 Alembic 管理；本地/测试才允许自动建表
    if settings.app_env != "production":
        await init_db()
    # 内置知识库幂等写入；表未就绪时只告警，命令入口仍可用（静态说明 + 按需重试）
    try:
        async with SessionLocal() as session:
            await agent_knowledge_service.ensure_seeded(session)
    except Exception:  # noqa: BLE001 初始化失败不阻断服务启动
        logger.warning("Agent 知识库初始化失败，将在首次命令访问时重试", exc_info=True)
    # 管理员绑定由环境变量驱动：账号尚未注册或表未就绪时只告警，不阻断启动
    try:
        async with SessionLocal() as session:
            await admin_service.ensure_admin_bootstrap(session)
    except Exception:  # noqa: BLE001
        logger.warning("管理员启动绑定失败，可在注册后自动生效或运行脚本", exc_info=True)
    # 进程重启后残留的简历任务不会被执行，启动时标记为可重试失败，避免前端无限轮询
    await resume_service.recover_interrupted_tasks()
    # 学习规划同理：GENERATING 残留计划标记为可重试失败
    try:
        await study_plan_service.recover_interrupted_plans()
    except Exception:  # noqa: BLE001 表未就绪时不影响启动
        logger.warning("学习规划残留任务恢复失败，将在下次创建时兜底", exc_info=True)
    yield
    await dispose_db()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

register_exception_handlers(app)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex
    set_request_id(request_id)

    response = await call_next(request)

    response.headers["X-Request-Id"] = request_id
    response.headers["X-API-Version"] = "v1"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith(AUTH_PATH_PREFIX):
        response.headers["Cache-Control"] = "no-store"
    return response


# CORS 后注册即位于最外层，异常响应同样能带上跨域头；未配置白名单则不注册
_CORS_ORIGINS = settings.cors_origin_list
if _CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_CORS_ORIGINS,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-Id", "X-API-Version"],
    )


# ---------------------------------------------------------------- 路由注册区
app.include_router(auth.router, prefix=settings.api_v1_prefix)
app.include_router(users.router, prefix=settings.api_v1_prefix)
app.include_router(ai.router, prefix=settings.api_v1_prefix)
app.include_router(jobs.router, prefix=settings.api_v1_prefix)
app.include_router(jobs.company_router, prefix=settings.api_v1_prefix)
app.include_router(dashboard.router, prefix=settings.api_v1_prefix)
app.include_router(tech_frontier.router, prefix=settings.api_v1_prefix)
app.include_router(study_plans.router, prefix=settings.api_v1_prefix)
app.include_router(learning.router, prefix=settings.api_v1_prefix)
app.include_router(reports.router, prefix=settings.api_v1_prefix)
app.include_router(resume_templates.router, prefix=settings.api_v1_prefix)
app.include_router(resumes.router, prefix=settings.api_v1_prefix)
app.include_router(messages.router, prefix=settings.api_v1_prefix)
app.include_router(agent.router, prefix=settings.api_v1_prefix)
app.include_router(assistant.router, prefix=settings.api_v1_prefix)
app.include_router(community.router, prefix=settings.api_v1_prefix)
app.include_router(moderation_admin.router, prefix=settings.api_v1_prefix)
app.include_router(team.router, prefix=settings.api_v1_prefix)
app.include_router(admin.router, prefix=settings.api_v1_prefix)
app.include_router(platform_ai_admin.router, prefix=settings.api_v1_prefix)
app.include_router(feedback.router, prefix=settings.api_v1_prefix)
app.include_router(feedback.admin_router, prefix=settings.api_v1_prefix)
app.include_router(meta.router, prefix=settings.api_v1_prefix)
app.include_router(changelog.router, prefix=settings.api_v1_prefix)
app.include_router(health.router, prefix=settings.api_v1_prefix)
# 根路径探针：/healthz（云平台/容器默认探测路径）
app.include_router(health.router)
# 后续按资源新增 `app/routers/<resource>.py` 后，在此统一挂载。
# ------------------------------------------------------------- 路由注册区结束
