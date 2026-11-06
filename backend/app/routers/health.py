"""健康检查：应用存活 + 数据库连通性 + 产物存储目录可写。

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
from app.services.resume import storage_root
from app.utils.context import iso_now

router = APIRouter(tags=["健康检查"])


def _storage_check() -> dict:
    """写入并删除探针文件：比 os.access 更可靠，能发现只读挂载/磁盘满。"""
    started = time.perf_counter()
    try:
        root = storage_root()
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".health_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except OSError as exc:
        raise ApiError(90002, "存储目录不可写") from exc
    return {
        "ok": True,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


@router.get("/healthz", summary="健康检查（DB 连通性 / 存储可写 / 版本）")
@router.get("/health", include_in_schema=False)
async def healthz(db: AsyncSession = Depends(get_db)):
    started = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:  # 依赖不可用时不暴露底层错误细节
        raise ApiError(90002) from exc
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    storage = _storage_check()
    return success(
        {
            "status": "ok",
            "checks": {
                "database": {"ok": True, "latency_ms": latency_ms},
                "storage": storage,
            },
            "env": settings.app_env,
            "version": settings.app_version,
            "server_time": iso_now(),
        }
    )
