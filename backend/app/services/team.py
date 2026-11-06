"""团队招募申请服务：公开提交（防刷）+ 管理员分页与状态流转。"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import TeamApplication, User
from app.utils.context import iso_now, utcnow

STATUS_LABELS = {
    "PENDING": "待处理",
    "CONTACTED": "已联系",
    "REJECTED": "不合适",
}

_URL_PATTERN = re.compile(r"https?://", re.IGNORECASE)
_SPAM_MARKERS = (
    "代写代发",
    "刷单",
    "博彩",
    "贷款秒批",
    "办证",
    "高额返利",
)


def _text_blob(payload) -> str:
    return " ".join(
        [
            payload.name,
            payload.student_id_or_department,
            " ".join(payload.roles),
            payload.skills_experience,
            payload.weekly_hours,
            payload.contact,
            payload.portfolio_url or "",
            payload.extra_notes or "",
        ]
    )


def _looks_like_spam(payload) -> bool:
    """保守的垃圾内容识别：只拦明显机器灌水，避免误伤正常申请。"""
    blob = _text_blob(payload)
    if len(_URL_PATTERN.findall(blob)) > 5:
        return True
    lowered = blob.casefold()
    if any(marker in lowered for marker in _SPAM_MARKERS):
        return True
    for value in (payload.skills_experience, payload.extra_notes or ""):
        text = value.strip()
        if len(text) >= 30 and len(set(text)) <= max(4, len(text) // 30):
            return True
        if len(text) >= 30:
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            if len(lines) >= 4 and len(set(lines)) == 1:
                return True
    return False


def _application_payload(application: TeamApplication, *, include_admin: bool = False):
    payload: dict[str, Any] = {
        "id": application.id,
        "name": application.name,
        "student_id_or_department": application.student_id_or_department,
        "roles": application.roles or [],
        "skills_experience": application.skills_experience,
        "weekly_hours": application.weekly_hours,
        "contact": application.contact,
        "portfolio_url": application.portfolio_url,
        "extra_notes": application.extra_notes,
        "status": application.status,
        "status_label": STATUS_LABELS.get(application.status, application.status),
        "created_at": iso_now(application.created_at),
        "updated_at": iso_now(application.updated_at),
    }
    if include_admin:
        payload["handled_by"] = application.handled_by
        payload["handled_at"] = iso_now(application.handled_at)
    return payload


async def create_application(db: AsyncSession, payload) -> dict[str, Any]:
    if _looks_like_spam(payload):
        raise ApiError(11001, "申请内容疑似垃圾信息，请填写真实的技能与经历后重试")

    window_start = utcnow() - timedelta(hours=settings.team_application_duplicate_window_hours)
    duplicate_id = await db.scalar(
        select(TeamApplication.id)
        .where(
            TeamApplication.contact == payload.contact,
            TeamApplication.created_at >= window_start,
        )
        .limit(1)
    )
    if duplicate_id:
        raise ApiError(11002, "请勿重复提交，我们已收到你的申请，会尽快联系你")

    application = TeamApplication(
        name=payload.name,
        student_id_or_department=payload.student_id_or_department,
        roles=payload.roles,
        skills_experience=payload.skills_experience,
        weekly_hours=payload.weekly_hours,
        contact=payload.contact,
        portfolio_url=payload.portfolio_url,
        extra_notes=payload.extra_notes or "",
        status="PENDING",
    )
    db.add(application)
    await db.commit()
    await db.refresh(application)
    return {
        "id": application.id,
        "status": application.status,
        "status_label": STATUS_LABELS.get(application.status, application.status),
        "created_at": iso_now(application.created_at),
    }


async def list_applications(
    db: AsyncSession, *, status: str | None, page: int, page_size: int
) -> dict[str, Any]:
    conditions = []
    if status:
        conditions.append(TeamApplication.status == status)

    count_statement = select(func.count()).select_from(TeamApplication)
    statement = select(TeamApplication)
    if conditions:
        count_statement = count_statement.where(*conditions)
        statement = statement.where(*conditions)
    total = (await db.scalar(count_statement)) or 0

    statement = (
        statement.order_by(TeamApplication.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list((await db.scalars(statement)).all())
    return {
        "items": [_application_payload(row, include_admin=True) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def update_application_status(
    db: AsyncSession, application_id: str, status: str, *, actor: User
) -> dict[str, Any]:
    application = await db.scalar(
        select(TeamApplication).where(TeamApplication.id == application_id)
    )
    if application is None:
        raise ApiError(11004, "申请不存在")
    if application.status == status:
        return _application_payload(application, include_admin=True)

    application.status = status
    if status == "PENDING":
        application.handled_by = None
        application.handled_at = None
    else:
        application.handled_by = actor.id
        application.handled_at = utcnow()
    await db.commit()
    await db.refresh(application)
    return _application_payload(application, include_admin=True)


__all__ = [
    "STATUS_LABELS",
    "create_application",
    "list_applications",
    "update_application_status",
]
