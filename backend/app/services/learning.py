"""学习资源服务：公开查询、推荐、后台 CRUD、批量导入、URL 参考导入与审计。"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.errors import ApiError
from app.learning import importer
from app.learning.fetch import FetchResult, fetch_reference
from app.models import (
    CATEGORY_COMPUTER,
    CATEGORY_FINANCE_ACCOUNTING,
    LearningResource,
    LearningResourceAudit,
    StudyPlan,
    StudyPlanTask,
    User,
)

logger = logging.getLogger("app.learning")

CATEGORY_LABELS = {
    CATEGORY_COMPUTER: "计算机类",
    CATEGORY_FINANCE_ACCOUNTING: "金融/财会类",
}
PUBLIC_STATUS = "PUBLISHED"


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def resource_payload(resource: LearningResource, *, include_body: bool = False) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": resource.slug,
        "slug": resource.slug,
        "title": resource.title,
        "category": resource.category,
        "category_label": CATEGORY_LABELS.get(resource.category, resource.category),
        "summary": resource.summary,
        "tags": resource.tags or [],
        "audience": resource.audience or [],
        "difficulty": resource.difficulty,
        "estimated_minutes": resource.estimated_minutes,
        "status": resource.status,
        "sort_weight": resource.sort_weight,
        "source_type": resource.source_type,
        "source_url": resource.source_url,
        "fetched_at": _iso(resource.fetched_at),
        "original_title": resource.original_title,
        "created_at": _iso(resource.created_at),
        "updated_at": _iso(resource.updated_at),
    }
    if include_body:
        payload["body_markdown"] = resource.body_markdown
    return payload


def _matches(resource: LearningResource, *, tag: str | None, audience: str | None) -> bool:
    if tag:
        tokens = {str(item).casefold() for item in (resource.tags or [])}
        if tag.casefold() not in tokens:
            return False
    if audience:
        tokens = {str(item).casefold() for item in (resource.audience or [])}
        if audience.casefold() not in tokens:
            return False
    return True


async def list_resources(
    db: AsyncSession,
    *,
    category: str | None,
    tags: list[str] | None,
    audience: str | None,
    difficulty: str | None,
    q: str | None,
    page: int,
    page_size: int,
    include_all_statuses: bool = False,
    status: str | None = None,
) -> dict[str, Any]:
    conditions = []
    if not include_all_statuses:
        conditions.append(LearningResource.status == PUBLIC_STATUS)
    elif status:
        conditions.append(LearningResource.status == status)
    if category:
        conditions.append(LearningResource.category == category)
    if difficulty:
        conditions.append(LearningResource.difficulty == difficulty)

    statement = select(LearningResource)
    if conditions:
        statement = statement.where(*conditions)
    statement = statement.order_by(
        LearningResource.sort_weight.desc(), LearningResource.created_at.desc()
    )
    rows = list((await db.scalars(statement)).all())

    keyword = (q or "").strip().casefold()
    if keyword:
        rows = [
            row
            for row in rows
            if keyword in row.title.casefold()
            or keyword in (row.summary or "").casefold()
            or keyword in " ".join(row.tags or []).casefold()
        ]
    for tag in tags or []:
        rows = [row for row in rows if _matches(row, tag=tag, audience=None)]
    if audience:
        rows = [row for row in rows if _matches(row, tag=None, audience=audience)]

    total = len(rows)
    start = (page - 1) * page_size
    return {
        "items": [resource_payload(row) for row in rows[start : start + page_size]],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": start + page_size < total,
    }


async def get_resource(
    db: AsyncSession, resource_id: str, *, public_only: bool = True
) -> LearningResource:
    statement = select(LearningResource).where(LearningResource.slug == resource_id)
    if public_only:
        statement = statement.where(LearningResource.status == PUBLIC_STATUS)
    resource = await db.scalar(statement)
    if resource is None:
        # 草稿/归档与不存在使用同一语义，避免泄露未发布内容
        raise ApiError(70011)
    return resource


async def recommendations(
    db: AsyncSession,
    user: User,
    *,
    plan_id: str | None,
    limit: int,
) -> dict[str, Any]:
    if plan_id:
        plan = await db.scalar(
            select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.user_id == user.id)
        )
        if plan is None:
            raise ApiError(10002, "学习计划不存在")
    else:
        plan = await db.scalar(
            select(StudyPlan)
            .where(StudyPlan.user_id == user.id, StudyPlan.status == "ACTIVE")
            .order_by(StudyPlan.created_at.desc())
        )
    if plan is None:
        return {
            "plan": None,
            "reason": "NO_ACTIVE_PLAN",
            "items": [],
            "matched_skills": [],
        }

    tasks = list(
        (await db.scalars(select(StudyPlanTask).where(StudyPlanTask.plan_id == plan.id))).all()
    )
    terms: list[str] = []
    for task in tasks:
        for value in (task.skill_name, task.skill_code):
            if value and value not in terms:
                terms.append(value)
    for skill in (plan.gap_summary or {}).get("skills") or []:
        for key in ("skill_name", "skill_code"):
            value = skill.get(key)
            if value and value not in terms:
                terms.append(value)

    rows = list(
        (
            await db.scalars(
                select(LearningResource).where(LearningResource.status == PUBLIC_STATUS)
            )
        ).all()
    )
    scored: list[tuple[int, LearningResource, list[str]]] = []
    for resource in rows:
        tags = [str(item).casefold() for item in (resource.tags or [])]
        title = resource.title.casefold()
        matched: list[str] = []
        for term in terms:
            folded = term.casefold()
            if folded in tags or folded in title:
                matched.append(term)
        if not matched:
            continue
        scored.append((len(matched), resource, matched))
    scored.sort(key=lambda item: (item[0], item[1].sort_weight), reverse=True)

    items = [
        {
            "resource": resource_payload(resource),
            "matched_skills": matched,
            "score": score,
        }
        for score, resource, matched in scored[:limit]
    ]
    return {
        "plan": {
            "id": plan.id,
            "title": plan.title,
            "target_job_title": plan.target_job_title,
        },
        "reason": "MATCHED" if items else "NO_MATCH",
        "items": items,
        "matched_skills": terms,
    }


def _audit(
    db: AsyncSession,
    resource: LearningResource,
    *,
    actor_id: str | None,
    action: str,
    changed_fields: list[str],
    summary: str,
) -> None:
    db.add(
        LearningResourceAudit(
            resource_id=resource.id,
            actor_id=actor_id,
            action=action,
            changed_fields=changed_fields,
            summary=summary[:300],
        )
    )


async def create_resource(
    db: AsyncSession, payload, *, actor: User
) -> dict[str, Any]:
    slug = payload.slug or f"custom-{uuid.uuid4().hex[:10]}"
    if await db.scalar(select(LearningResource.id).where(LearningResource.slug == slug)):
        raise ApiError(70013, f"资源 id 已存在：{slug}")

    resource = LearningResource(
        slug=slug,
        title=payload.title,
        category=payload.category,
        summary=payload.summary,
        tags=payload.tags,
        audience=payload.audience,
        difficulty=payload.difficulty,
        estimated_minutes=payload.estimated_minutes,
        body_markdown=payload.body_markdown,
        status=payload.status,
        sort_weight=payload.sort_weight,
        source_type="MANUAL",
        created_by=actor.id,
    )
    db.add(resource)
    await db.flush()
    _audit(
        db,
        resource,
        actor_id=actor.id,
        action="CREATE",
        changed_fields=["created"],
        summary=f"创建资源 {resource.slug}（{resource.status}）",
    )
    await db.commit()
    await db.refresh(resource)
    return resource_payload(resource, include_body=True)


async def update_resource(
    db: AsyncSession,
    resource_id: str,
    payload,
    *,
    actor: User,
) -> dict[str, Any]:
    resource = await get_resource(db, resource_id, public_only=False)
    changes = payload.model_dump(exclude_unset=True)

    changed_fields: list[str] = []
    for field, value in changes.items():
        if getattr(resource, field) != value:
            setattr(resource, field, value)
            changed_fields.append(field)
    if not changed_fields:
        return resource_payload(resource, include_body=True)

    if "status" in changed_fields:
        action = {
            "PUBLISHED": "PUBLISH",
            "DRAFT": "UNPUBLISH",
            "ARCHIVED": "ARCHIVE",
        }.get(resource.status, "UPDATE")
    elif changed_fields == ["sort_weight"]:
        action = "SORT"
    else:
        action = "UPDATE"

    _audit(
        db,
        resource,
        actor_id=actor.id,
        action=action,
        changed_fields=changed_fields,
        summary=f"更新资源 {resource.slug}：{', '.join(changed_fields)}",
    )
    await db.commit()
    await db.refresh(resource)
    return resource_payload(resource, include_body=True)


async def list_audits(
    db: AsyncSession, resource_id: str, *, page: int, page_size: int
) -> dict[str, Any]:
    resource = await get_resource(db, resource_id, public_only=False)
    total = (
        await db.scalar(
            select(func.count())
            .select_from(LearningResourceAudit)
            .where(LearningResourceAudit.resource_id == resource.id)
        )
    ) or 0
    rows = list(
        (
            await db.scalars(
                select(LearningResourceAudit)
                .where(LearningResourceAudit.resource_id == resource.id)
                .order_by(LearningResourceAudit.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "action": row.action,
                "actor_id": row.actor_id,
                "changed_fields": row.changed_fields or [],
                "summary": row.summary,
                "created_at": _iso(row.created_at),
            }
            for row in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def import_markdown_files(
    db: AsyncSession, files: list[tuple[str, str]], *, actor: User
) -> dict[str, Any]:
    documents = []
    failures: list[dict[str, str]] = []
    for filename, content in files:
        fallback = filename.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        try:
            documents.append(
                importer.document_from_text(content, fallback_slug=fallback)
            )
        except ValueError as exc:
            failures.append({"file": filename, "reason": str(exc)})

    if documents:
        result = await importer.upsert_documents(
            db, documents, refresh=True, actor_id=actor.id
        )
    else:
        result = {"inserted": 0, "updated": 0, "skipped": 0, "items": []}
    result["failures"] = failures
    return result


def _guess_category(title: str, markdown: str) -> str:
    text = f"{title}\n{markdown[:2000]}"
    finance_keywords = ("财务", "会计", "金融", "审计", "报表", "税务")
    if any(keyword in text for keyword in finance_keywords):
        return CATEGORY_FINANCE_ACCOUNTING
    return CATEGORY_COMPUTER


def _save_reference(db: AsyncSession, result: FetchResult, *, actor: User) -> LearningResource:
    slug = f"ref-{uuid.uuid4().hex[:10]}"
    title = (result.title or "未命名参考资源")[:160]
    resource = LearningResource(
        slug=slug,
        title=title,
        category=_guess_category(title, result.markdown),
        summary=importer.summary_from_body(result.markdown),
        tags=[],
        audience=[],
        difficulty="BEGINNER",
        estimated_minutes=30,
        body_markdown=result.markdown,
        status="DRAFT",
        sort_weight=0,
        source_type="URL_IMPORT",
        source_url=result.url,
        fetched_at=result.fetched_at,
        original_title=result.title or None,
        created_by=actor.id,
    )
    db.add(resource)
    return resource


async def import_reference(
    db: AsyncSession, url: str, *, actor: User, fetcher=None
) -> dict[str, Any]:
    fetch = fetcher or fetch_reference
    result = await run_in_threadpool(fetch, url)
    resource = _save_reference(db, result, actor=actor)
    await db.flush()
    _audit(
        db,
        resource,
        actor_id=actor.id,
        action="URL_IMPORT",
        changed_fields=["created"],
        summary=f"参考链接导入 {result.url}",
    )
    await db.commit()
    await db.refresh(resource)
    payload = resource_payload(resource, include_body=True)
    payload["preview_markdown"] = result.markdown[:4000]
    return payload


__all__ = [
    "CATEGORY_LABELS",
    "create_resource",
    "get_resource",
    "import_markdown_files",
    "import_reference",
    "list_audits",
    "list_resources",
    "recommendations",
    "resource_payload",
    "update_resource",
]
