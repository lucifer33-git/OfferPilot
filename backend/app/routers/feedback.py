"""用户反馈路由：公开提交 + 管理端列表/状态流转。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError, success
from app.core.rate_limit import feedback_ip_limiter, feedback_user_limiter
from app.db.session import get_db
from app.dependencies.auth import (
    get_current_user,
    get_current_user_optional,
    require_admin,
)
from app.models import User
from app.schemas.feedback import (
    FeedbackCreate,
    FeedbackStatus,
    FeedbackStatusUpdate,
)
from app.services import feedback as feedback_service
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/feedback", tags=["反馈"])
admin_router = APIRouter(prefix="/admin/feedback", tags=["反馈管理"])


def _client_ip(request: Request) -> str:
    client = request.client
    return resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )


def _enforce(limiter, key: str, *, limit: int, window_seconds: int) -> None:
    retry_after = limiter.check(key, limit=limit, window_seconds=window_seconds)
    if retry_after is not None:
        raise ApiError(10004, headers={"Retry-After": str(retry_after)})


@router.post("", summary="提交用户反馈（登录用户与游客均可）")
async def submit_feedback(
    payload: FeedbackCreate,
    request: Request,
    user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    ip_key = f"ip:{_client_ip(request)}"
    if user is None:
        # 游客只允许更低频次，先把入口做通，避免被脚本批量灌水
        _enforce(
            feedback_ip_limiter,
            ip_key,
            limit=settings.feedback_guest_ip_limit_per_hour,
            window_seconds=3600,
        )
    else:
        _enforce(
            feedback_ip_limiter,
            ip_key,
            limit=settings.feedback_ip_limit_per_hour,
            window_seconds=3600,
        )
        _enforce(
            feedback_user_limiter,
            f"user:{user.id}",
            limit=settings.feedback_user_limit_per_hour,
            window_seconds=3600,
        )
    return success(await feedback_service.create_feedback(db, payload=payload, user=user))


@router.get("/mine", summary="我的反馈列表（登录用户）")
async def list_my_feedback(
    status: FeedbackStatus | None = Query(None),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await feedback_service.list_my_feedback(
            db,
            user=user,
            status=status,
            page=page,
            page_size=page_size,
        )
    )


@admin_router.get("", summary="反馈列表（按学校隔离，状态筛选 + 分页）")
async def list_feedback(
    status: FeedbackStatus | None = Query(None),
    school_code: str | None = Query(None, max_length=32, description="仅 SUPER_ADMIN 生效"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await feedback_service.list_feedback(
            db,
            actor=actor,
            status=status,
            school_code=school_code,
            page=page,
            page_size=page_size,
        )
    )


@admin_router.patch("/{feedback_id}", summary="更新反馈处理状态")
async def update_feedback_status(
    feedback_id: str,
    payload: FeedbackStatusUpdate,
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await feedback_service.update_feedback_status(
            db, actor=actor, feedback_id=feedback_id, status=payload.status
        )
    )
