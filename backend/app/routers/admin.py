"""管理员管理接口：仅 SUPER_ADMIN 可调用。

- 列表支持按学校筛选；
- 授予/变更使用 `PUT /admin/admins/{student_id}`（幂等）；
- 撤销使用 `DELETE /admin/admins/{student_id}`，账号本身保留；
- 最后一个 SUPER_ADMIN 不可降级或撤销（服务端硬约束）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import require_super_admin
from app.models import User
from app.schemas.admin import AdminRoleUpdate
from app.services import admin as admin_service
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/admin", tags=["管理端"])


def _client_ip(request: Request) -> str:
    client = request.client
    return resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )


@router.get("/admins", summary="管理员列表（仅超级管理员，可按学校筛选）")
async def list_admins(
    school_code: str | None = Query(None, max_length=32, description="SUFE / BUPT / WHUT"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await admin_service.list_admins(
            db, school_code=school_code, page=page, page_size=page_size
        )
    )


@router.put("/admins/{student_id}", summary="授予 / 变更管理员（仅超级管理员）")
async def set_admin_role(
    student_id: str,
    payload: AdminRoleUpdate,
    request: Request,
    actor: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await admin_service.set_admin_role(
            db,
            actor=actor,
            student_id=student_id,
            role=payload.role,
            school_code=payload.school_code,
            source_ip=_client_ip(request),
        )
    )


@router.delete("/admins/{student_id}", summary="撤销管理员（仅超级管理员）")
async def revoke_admin(
    student_id: str,
    request: Request,
    actor: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await admin_service.revoke_admin(
            db,
            actor=actor,
            student_id=student_id,
            source_ip=_client_ip(request),
        ),
        message="revoked",
    )
