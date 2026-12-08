"""用户反馈服务：提交（防刷/去重/垃圾拦截）、后台列表与状态流转。

权限口径：
- 登录用户与游客均可提交；
- `SCHOOL_ADMIN` / `SUPER_ADMIN` 可查看与处理全部反馈。
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import FEEDBACK_STATUSES, User, UserFeedback
from app.utils.context import iso_now, utcnow
from app.utils.spam import looks_like_spam

TYPE_LABELS = {
    "FEATURE_SUGGESTION": "功能建议",
    "PROBLEM_REPORT": "问题反馈",
    "CONTENT_CORRECTION": "内容纠错",
    "OTHER": "其他",
}
STATUS_LABELS = {
    "NEW": "待处理",
    "PROCESSING": "处理中",
    "RESOLVED": "已解决",
    "CLOSED": "已关闭",
}


def _payload(feedback: UserFeedback) -> dict[str, Any]:
    return {
        "id": feedback.id,
        "user_id": feedback.user_id,
        "type": feedback.type,
        "type_label": TYPE_LABELS.get(feedback.type, feedback.type),
        "content": feedback.content,
        "contact": feedback.contact,
        "page_path": feedback.page_path,
        "status": feedback.status,
        "status_label": STATUS_LABELS.get(feedback.status, feedback.status),
        "handled_by": feedback.handled_by,
        "handled_at": iso_now(feedback.handled_at) if feedback.handled_at else None,
        "created_at": iso_now(feedback.created_at),
        "updated_at": iso_now(feedback.updated_at),
    }


def _clean_contact(raw: str | None) -> str | None:
    contact = (raw or "").strip()
    return contact or None


async def create_feedback(
    db: AsyncSession,
    *,
    payload,
    user: User | None,
) -> dict[str, Any]:
    content = (payload.content or "").strip()
    if len(content) < 5:
        raise ApiError(10001, "反馈内容至少 5 个字")
    if len(content) > settings.feedback_content_max_length:
        raise ApiError(
            10001, f"反馈内容不能超过 {settings.feedback_content_max_length} 个字"
        )

    contact = _clean_contact(payload.contact)
    if looks_like_spam(
        blob_fields=[content, contact, payload.page_path],
        repeat_check_fields=[content],
    ):
        raise ApiError(11001, "反馈内容疑似垃圾信息，请修改后重试")

    # 同一联系方式短时重复提交：去重窗口内视为重复
    if contact and settings.feedback_duplicate_window_hours > 0:
        window_start = utcnow() - timedelta(hours=settings.feedback_duplicate_window_hours)
        duplicated = await db.scalar(
            select(func.count())
            .select_from(UserFeedback)
            .where(
                UserFeedback.contact == contact,
                UserFeedback.created_at >= window_start,
            )
        )
        if duplicated:
            raise ApiError(11002)

    feedback = UserFeedback(
        user_id=user.id if user else None,
        type=payload.type,
        content=content,
        contact=contact,
        page_path=(payload.page_path or "").strip() or None,
        status="NEW",
    )
    db.add(feedback)
    await db.commit()
    await db.refresh(feedback)
    return _payload(feedback)


async def list_feedback(
    db: AsyncSession,
    *,
    actor: User,
    status: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    conditions = []
    if status:
        conditions.append(UserFeedback.status == status)

    total = int(
        (
            await db.scalar(
                select(func.count()).select_from(UserFeedback).where(*conditions)
            )
        )
        or 0
    )
    rows = list(
        (
            await db.scalars(
                select(UserFeedback)
                .where(*conditions)
                .order_by(UserFeedback.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    return {
        "items": [_payload(row) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def list_my_feedback(
    db: AsyncSession,
    *,
    user: User,
    status: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    """登录用户查看自己提交过的反馈（游客提交的记录不归属账号）。"""
    conditions = [UserFeedback.user_id == user.id]
    if status:
        conditions.append(UserFeedback.status == status)

    total = int(
        (
            await db.scalar(
                select(func.count()).select_from(UserFeedback).where(*conditions)
            )
        )
        or 0
    )
    rows = list(
        (
            await db.scalars(
                select(UserFeedback)
                .where(*conditions)
                .order_by(UserFeedback.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    return {
        "items": [_payload(row) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def update_feedback_status(
    db: AsyncSession,
    *,
    actor: User,
    feedback_id: str,
    status: str,
) -> dict[str, Any]:
    if status not in FEEDBACK_STATUSES:
        raise ApiError(10001, "反馈状态非法")

    feedback = await db.scalar(select(UserFeedback).where(UserFeedback.id == feedback_id))
    if feedback is None:
        raise ApiError(10002, "反馈不存在")

    if feedback.status != status:
        feedback.status = status
    feedback.handled_by = actor.id
    feedback.handled_at = utcnow()
    await db.commit()
    await db.refresh(feedback)
    return _payload(feedback)


__all__ = [
    "STATUS_LABELS",
    "TYPE_LABELS",
    "create_feedback",
    "list_feedback",
    "list_my_feedback",
    "update_feedback_status",
]
