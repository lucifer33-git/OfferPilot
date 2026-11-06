"""团队招募申请：公开提交（限流/防刷），管理员读取与状态流转。

不提供任何公开查询口：申请内容只能由 ADMIN 读取。
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError, success
from app.core.rate_limit import team_application_ip_limiter
from app.db.session import get_db
from app.dependencies.auth import require_admin
from app.models import User
from app.schemas.team import TeamApplicationCreate, TeamApplicationUpdate
from app.services import team as team_service
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/team", tags=["团队招募"])

ApplicationStatus = Literal["PENDING", "CONTACTED", "REJECTED"]


def _client_ip(request: Request) -> str:
    client = request.client
    return resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )


def _enforce_submit_limit(request: Request) -> None:
    retry_after = team_application_ip_limiter.check(
        f"ip:{_client_ip(request)}",
        limit=settings.team_application_ip_limit_per_hour,
        window_seconds=3600,
    )
    if retry_after is not None:
        raise ApiError(10004, headers={"Retry-After": str(retry_after)})


@router.post("/applications", status_code=201, summary="提交团队招募申请（公开）")
async def submit_application(
    payload: TeamApplicationCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _enforce_submit_limit(request)
    data = await team_service.create_application(db, payload)
    return success(data, message="created", status_code=201)


@router.get("/applications", summary="申请列表（管理员）")
async def list_applications(
    status: ApplicationStatus | None = Query(None, description="PENDING / CONTACTED / REJECTED"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await team_service.list_applications(
            db, status=status, page=page, page_size=page_size
        )
    )


@router.patch("/applications/{application_id}", summary="更新申请状态（管理员）")
async def update_application(
    application_id: str,
    payload: TeamApplicationUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await team_service.update_application_status(
            db, application_id, payload.status, actor=admin
        )
    )
