"""管理端内容审核接口：待审队列、人工处置与留痕查询。

鉴权：`SCHOOL_ADMIN` / `SUPER_ADMIN`（`require_admin`）。
学校隔离由服务层兜底：SCHOOL_ADMIN 仅本校作者内容，越权统一 `403 / 20008`。
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import require_admin
from app.models import User
from app.schemas.moderation import ModerationReviewRequest
from app.services import moderation_admin as service
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/admin/moderation", tags=["管理端内容审核"])

ReviewStatus = Literal["PENDING", "PUBLISHED", "REMOVED"]
ContentTypeFilter = Literal["POST", "COMMENT"]
DecisionFilter = Literal["allow", "flag", "block"]
ActionFilter = Literal["APPROVE", "REJECT", "HIDE"]


def _client_ip(request: Request) -> str:
    client = request.client
    return resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )


@router.get("/posts", summary="帖子审核队列（按状态、命中原因、学校筛选）")
async def list_posts(
    status: ReviewStatus = Query("PENDING", description="默认待审核"),
    reason_code: str | None = Query(None, max_length=32, description="命中原因码"),
    school_code: str | None = Query(None, max_length=32, description="仅 SUPER_ADMIN 生效"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await service.list_posts_for_review(
            db,
            actor=actor,
            status=status,
            reason_code=reason_code,
            school_code=school_code,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/comments", summary="评论审核队列（按状态、命中原因、学校筛选）")
async def list_comments(
    status: ReviewStatus = Query("PENDING", description="默认待审核"),
    reason_code: str | None = Query(None, max_length=32, description="命中原因码"),
    school_code: str | None = Query(None, max_length=32, description="仅 SUPER_ADMIN 生效"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await service.list_comments_for_review(
            db,
            actor=actor,
            status=status,
            reason_code=reason_code,
            school_code=school_code,
            page=page,
            page_size=page_size,
        )
    )


@router.patch("/posts/{post_id}", summary="处置帖子：通过 / 驳回 / 下架")
async def review_post(
    post_id: str,
    payload: ModerationReviewRequest,
    request: Request,
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await service.review_content(
            db,
            actor=actor,
            content_type=service.CONTENT_POST,
            content_id=post_id,
            action=payload.action,
            reason=payload.reason,
            source_ip=_client_ip(request),
        )
    )


@router.patch("/comments/{comment_id}", summary="处置评论：通过 / 驳回 / 下架")
async def review_comment(
    comment_id: str,
    payload: ModerationReviewRequest,
    request: Request,
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await service.review_content(
            db,
            actor=actor,
            content_type=service.CONTENT_COMMENT,
            content_id=comment_id,
            action=payload.action,
            reason=payload.reason,
            source_ip=_client_ip(request),
        )
    )


@router.get("/records", summary="原始审核记录（按内容、结论、学校筛选）")
async def list_records(
    content_type: ContentTypeFilter | None = Query(None),
    content_id: str | None = Query(None, max_length=36),
    decision: DecisionFilter | None = Query(None),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await service.list_records(
            db,
            actor=actor,
            content_type=content_type,
            content_id=content_id,
            decision=decision,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/actions", summary="人工处置留痕（谁在何时做了什么、理由）")
async def list_actions(
    content_type: ContentTypeFilter | None = Query(None),
    content_id: str | None = Query(None, max_length=36),
    action: ActionFilter | None = Query(None),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    actor: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await service.list_actions(
            db,
            actor=actor,
            content_type=content_type,
            content_id=content_id,
            action=action,
            page=page,
            page_size=page_size,
        )
    )
