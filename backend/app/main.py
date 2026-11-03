"""应用入口：装配中间件、异常处理与路由。

在 backend 目录下运行：

    uvicorn app.main:app --reload
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.db.session import dispose_db, init_db
from app.routers import auth, users
from app.utils.context import set_request_id

AUTH_PATH_PREFIX = f"{settings.api_v1_prefix}/auth"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await init_db()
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


# ---------------------------------------------------------------- 路由注册区
app.include_router(auth.router, prefix=settings.api_v1_prefix)
app.include_router(users.router, prefix=settings.api_v1_prefix)
# 后续按资源新增 `app/routers/<resource>.py` 后，在此统一挂载。
# ------------------------------------------------------------- 路由注册区结束
