"""技术前沿动态：只读看板接口（访客可读）。

条目只含仓库名 / 语言 / star / 简介，不返回仓库 URL，也不提供任何投递入口。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user_optional
from app.models import User
from app.services import tech_frontier as tech_frontier_service

router = APIRouter(prefix="/dashboard/tech-frontier", tags=["看板"])


@router.get("", summary="技术前沿动态（访客可读）")
async def tech_frontier(
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(
        settings.tech_frontier_default_page_size,
        ge=1,
        le=settings.tech_frontier_max_page_size,
        description="每页代表条目数",
    ),
    top_n: int = Query(
        settings.tech_frontier_top_n,
        ge=1,
        le=30,
        description="语言 / topic 聚合返回的 Top N",
    ),
    _: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await tech_frontier_service.tech_frontier_overview(
            db, page=page, page_size=page_size, top_n=top_n
        )
    )
