"""看板聚合：首页指标 + 推荐岗位 + 市场聚合明细（访客可读公开指标）。

所有市场类响应都带 `market_meta`（样本量 / 采集时间 / 来源说明），前端需展示。
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user_optional
from app.models import User
from app.services import job as job_service
from app.services import market as market_service

router = APIRouter(prefix="/dashboard", tags=["看板"])


@router.get("", summary="首页指标与推荐岗位（访客可读）")
async def dashboard(
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success(await job_service.dashboard_summary(db, current_user))


@router.get("/market", summary="市场聚合明细（访客可读）")
async def market_breakdown(
    dimension: Literal[
        "city", "industry", "education", "job_type", "identity", "major", "skill"
    ] = Query(
        "city",
        description=(
            "聚合维度：city / industry / education / job_type / identity / major / skill"
        ),
    ),
    limit: int = Query(20, ge=1, le=50, description="最多返回的分组数"),
    _: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success(await market_service.market_breakdown(db, dimension, limit))
