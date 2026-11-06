"""健康检查：应用存活 + 数据库连通性。

同时暴露根路径 `/healthz`（供容器/云平台探针）与 `/api/v1/healthz`。
不返回内部主机名、连接串或堆栈；依赖失败统一 90002。
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError, success
from app.db.session import get_db
from app.utils.context import iso_now

router = APIRouter(tags=["健康检查"])


@router.get("/healthz", summary="健康检查（DB 连通性）")
@router.get("/health", include_in_schema=False)
async def healthz(db: AsyncSession = Depends(get_db)):
    started = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:  # 依赖不可用时不暴露底层错误细节
        raise ApiError(90002) from exc
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    return success(
        {
            "status": "ok",
            "checks": {"database": {"ok": True, "latency_ms": latency_ms}},
            "env": settings.app_env,
            "version": settings.app_version,
            "server_time": iso_now(),
        }
    )
