"""交流社区接口：帖子列表 / 详情 / 发帖 / 评论。

写入前经过隐式内容审核（`app/services/moderation.py`）：
- allow 直接发布；flag 写入但置为 PENDING；block 返回 80003 且不落库。
列表与详情只返回 PUBLISHED 内容，字段按前端现有契约使用 camelCase。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user, get_current_user_optional
from app.models import User
from app.schemas.community import CommentCreate, PostCreate
from app.services import community as community_service

router = APIRouter(prefix="/community", tags=["交流社区"])


@router.get("/posts", summary="帖子列表（前端字段 list/page/pageSize/total）")
async def list_posts(
    page: int = Query(1, ge=1, le=100000, description="页码，从 1 开始"),
    page_size: int = Query(
        5, ge=1, le=50, alias="pageSize", description="每页条数，默认 5"
    ),
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await community_service.list_posts(
            db,
            page=page,
            page_size=page_size,
            viewer_id=current_user.id if current_user else None,
        )
    )


@router.get("/posts/{post_id}", summary="帖子详情（含已发布评论）")
async def get_post_detail(
    post_id: str,
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await community_service.get_post_detail(
            db, post_id, viewer_id=current_user.id if current_user else None
        )
    )


@router.post("/posts", status_code=201, summary="发帖（写入前隐式审核）")
async def create_post(
    payload: PostCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await community_service.create_post(db, current_user, payload)
    return success(data, message="created", status_code=201)


@router.post(
    "/posts/{post_id}/comments", status_code=201, summary="发表评论（写入前隐式审核）"
)
async def create_comment(
    post_id: str,
    payload: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await community_service.create_comment(db, current_user, post_id, payload)
    return success(data, message="created", status_code=201)
