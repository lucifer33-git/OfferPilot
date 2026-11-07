"""岗位-技能映射服务：角色解析、后台维护、学习方向缺口反馈查询。"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.learning.taxonomy import normalize_tags
from app.models import JobSkillProfile, LearningDemandFeedback
from app.utils.context import iso_now, utcnow

DEFAULT_FALLBACK_TAGS = ["计算机基础", "数据结构", "Git", "工程实践", "Linux"]
RESOURCE_REQUEST_DEDUPE_HOURS = 24


def profile_payload(profile: JobSkillProfile) -> dict[str, Any]:
    return {
        "role_key": profile.role_key,
        "role_name": profile.role_name,
        "category": profile.category,
        "aliases": profile.aliases or [],
        "skills": profile.skills or [],
        "fallback_tags": profile.fallback_tags or [],
        "status": profile.status,
        "sort_weight": profile.sort_weight,
        "created_at": iso_now(profile.created_at),
        "updated_at": iso_now(profile.updated_at),
    }


def feedback_payload(row: LearningDemandFeedback) -> dict[str, Any]:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "target_job_title": row.target_job_title,
        "role_key": row.role_key,
        "role_name": row.role_name,
        "direction_status": row.direction_status,
        "detected_skills": row.detected_skills or [],
        "source": row.source,
        "note": row.note or "",
        "status": row.status,
        "created_at": iso_now(row.created_at),
    }


def match_score(profile: JobSkillProfile, text: str) -> int:
    """岗位词与映射的匹配强度：完全相等 > 别名包含 > 无命中。"""
    folded = " ".join((text or "").split()).casefold()
    if not folded:
        return 0
    candidates = [profile.role_name, *(profile.aliases or [])]
    best = 0
    for candidate in candidates:
        alias = " ".join(str(candidate or "").split()).casefold()
        if not alias:
            continue
        if alias == folded:
            best = max(best, len(alias) + 10)
        elif alias in folded or folded in alias:
            best = max(best, len(alias))
    return best


def resolve_profile(
    profiles: list[JobSkillProfile], titles: list[str]
) -> JobSkillProfile | None:
    """按顺序用岗位词命中映射；同分时权重高的优先，再按 role_key 稳定排序。"""
    best: tuple[int, int, str, JobSkillProfile] | None = None
    for title in titles:
        for profile in profiles:
            score = match_score(profile, title)
            if score <= 0:
                continue
            key = (
                score,
                profile.sort_weight or 0,
                profile.role_key,
                profile,
            )
            if best is None or key[:3] > best[:3]:
                best = key
    return best[3] if best else None


async def list_active_profiles(db: AsyncSession) -> list[JobSkillProfile]:
    return list(
        (
            await db.scalars(
                select(JobSkillProfile)
                .where(JobSkillProfile.status == "ACTIVE")
                .order_by(JobSkillProfile.sort_weight.desc(), JobSkillProfile.role_key)
            )
        ).all()
    )


async def resolve_role(db: AsyncSession, titles: list[str]) -> JobSkillProfile | None:
    cleaned = [title for title in titles if title and title.strip()]
    if not cleaned:
        return None
    return resolve_profile(await list_active_profiles(db), cleaned)


def fallback_tags_for(profile: JobSkillProfile | None) -> list[str]:
    if profile is None:
        return list(DEFAULT_FALLBACK_TAGS)
    return normalize_tags(profile.fallback_tags or DEFAULT_FALLBACK_TAGS)


async def list_profiles(
    db: AsyncSession, *, status: str | None = None
) -> dict[str, Any]:
    statement = select(JobSkillProfile)
    if status:
        statement = statement.where(JobSkillProfile.status == status)
    statement = statement.order_by(
        JobSkillProfile.sort_weight.desc(), JobSkillProfile.role_key
    )
    rows = list((await db.scalars(statement)).all())
    return {
        "items": [profile_payload(row) for row in rows],
        "total": len(rows),
    }


async def update_profile(
    db: AsyncSession, role_key: str, payload
) -> dict[str, Any]:
    profile = await db.scalar(
        select(JobSkillProfile).where(JobSkillProfile.role_key == role_key)
    )
    if profile is None:
        raise ApiError(10002, "岗位映射不存在")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if field in {"aliases", "skills", "fallback_tags"}:
            value = normalize_tags(value)
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return profile_payload(profile)


async def list_feedback(
    db: AsyncSession,
    *,
    role_key: str | None,
    direction_status: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    conditions = []
    if role_key:
        conditions.append(LearningDemandFeedback.role_key == role_key)
    if direction_status:
        conditions.append(
            LearningDemandFeedback.direction_status == direction_status
        )
    base = select(func.count()).select_from(LearningDemandFeedback)
    if conditions:
        base = base.where(*conditions)
    total = int((await db.scalar(base)) or 0)

    statement = select(LearningDemandFeedback)
    if conditions:
        statement = statement.where(*conditions)
    statement = statement.order_by(
        LearningDemandFeedback.created_at.desc(), LearningDemandFeedback.id
    )
    rows = list(
        (
            await db.scalars(
                statement.offset((page - 1) * page_size).limit(page_size)
            )
        ).all()
    )
    return {
        "items": [feedback_payload(row) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def create_resource_request(
    db: AsyncSession, user, payload
) -> dict[str, Any]:
    """提交资料需求反馈：同用户同岗位 24 小时内去重，重复提交返回原记录。"""
    title = (payload.target_job_title or "").strip()
    if not title:
        raise ApiError(10001, "目标岗位不能为空")

    cutoff = utcnow() - timedelta(hours=RESOURCE_REQUEST_DEDUPE_HOURS)
    recent = list(
        (
            await db.scalars(
                select(LearningDemandFeedback).where(
                    LearningDemandFeedback.user_id == user.id,
                    LearningDemandFeedback.source == "RESOURCE_REQUEST",
                    LearningDemandFeedback.created_at >= cutoff,
                )
            )
        ).all()
    )
    existing = next(
        (
            row
            for row in recent
            if (row.target_job_title or "").strip().casefold() == title.casefold()
        ),
        None,
    )
    if existing is not None:
        return {
            **feedback_payload(existing),
            "created": False,
            "duplicate_window_hours": RESOURCE_REQUEST_DEDUPE_HOURS,
        }

    role = await resolve_role(db, [title])
    row = LearningDemandFeedback(
        user_id=user.id,
        target_job_title=title[:128],
        role_key=role.role_key if role else None,
        role_name=role.role_name if role else None,
        direction_status="MATCHED" if role else "RESOURCE_PENDING",
        detected_skills=normalize_tags(role.skills if role else []),
        source="RESOURCE_REQUEST",
        note=(payload.note or "").strip()[:500],
        status="PENDING",
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        **feedback_payload(row),
        "created": True,
        "duplicate_window_hours": RESOURCE_REQUEST_DEDUPE_HOURS,
    }


async def list_resource_requests(
    db: AsyncSession,
    *,
    status: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    """管理员视图：按岗位词聚合数量，便于按需求热度排优先级。"""
    conditions = [LearningDemandFeedback.source == "RESOURCE_REQUEST"]
    if status:
        conditions.append(LearningDemandFeedback.status == status)

    title_key = func.lower(LearningDemandFeedback.target_job_title)
    rows = await db.execute(
        select(
            title_key.label("title_key"),
            func.min(LearningDemandFeedback.target_job_title).label("target_job_title"),
            LearningDemandFeedback.role_key,
            LearningDemandFeedback.role_name,
            LearningDemandFeedback.status,
            func.count().label("count"),
            func.max(LearningDemandFeedback.created_at).label("latest_at"),
        )
        .where(*conditions)
        .group_by(
            title_key,
            LearningDemandFeedback.role_key,
            LearningDemandFeedback.role_name,
            LearningDemandFeedback.status,
        )
    )

    buckets: dict[str, dict[str, Any]] = {}
    for key, title, role_key, role_name, row_status, count, latest_at in rows:
        bucket = buckets.setdefault(
            key,
            {
                "target_job_title": title,
                "role_key": role_key,
                "role_name": role_name,
                "count": 0,
                "pending_count": 0,
                "latest_at": None,
            },
        )
        bucket["count"] += int(count or 0)
        if row_status == "PENDING":
            bucket["pending_count"] += int(count or 0)
        if latest_at and (
            bucket["latest_at"] is None or latest_at > bucket["latest_at"]
        ):
            bucket["latest_at"] = latest_at

    items = sorted(
        buckets.values(),
        key=lambda item: item["latest_at"] or "",
        reverse=True,
    )
    items.sort(key=lambda item: item["count"], reverse=True)
    for item in items:
        item["latest_at"] = iso_now(item["latest_at"])

    total = len(items)
    start = (page - 1) * page_size
    return {
        "items": items[start : start + page_size],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": start + page_size < total,
    }


def normalize_skill_names(values: list[str] | None) -> list[str]:
    return normalize_tags(values)


__all__ = [
    "DEFAULT_FALLBACK_TAGS",
    "RESOURCE_REQUEST_DEDUPE_HOURS",
    "create_resource_request",
    "fallback_tags_for",
    "feedback_payload",
    "list_active_profiles",
    "list_feedback",
    "list_profiles",
    "list_resource_requests",
    "match_score",
    "normalize_skill_names",
    "profile_payload",
    "resolve_profile",
    "resolve_role",
    "update_profile",
]
