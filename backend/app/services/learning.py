"""学习资源服务：公开查询、推荐、后台 CRUD、批量导入、URL 参考导入与审计。"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ai.guard import neutralize_untrusted
from app.core.errors import ApiError
from app.learning import importer
from app.learning.fetch import FetchResult, fetch_reference
from app.learning.taxonomy import normalize_tags, tag_score
from app.models import (
    CATEGORY_COMPUTER,
    CATEGORY_FINANCE_ACCOUNTING,
    JobSkillProfile,
    LearningResource,
    LearningResourceAudit,
    StudyPlan,
    StudyPlanTask,
    User,
)
from app.services.job_profiles import DEFAULT_FALLBACK_TAGS

logger = logging.getLogger("app.learning")

CATEGORY_LABELS = {
    CATEGORY_COMPUTER: "计算机类",
    CATEGORY_FINANCE_ACCOUNTING: "金融/财会类",
    "ENGLISH_GRAMMAR": "英语语法",
    "MATH_CALCULUS": "高等数学",
    "MATH_LINEAR_ALGEBRA": "线性代数",
    "MATH_PROB_STATS": "概率论与数理统计",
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

    gap_summary = plan.gap_summary or {}
    tasks = list(
        (await db.scalars(select(StudyPlanTask).where(StudyPlanTask.plan_id == plan.id))).all()
    )
    terms: list[str] = []
    for task in tasks:
        for value in (task.skill_name, task.skill_code):
            if value and value not in terms:
                terms.append(value)
    for skill in gap_summary.get("skills") or []:
        for key in ("skill_name", "skill_code"):
            value = skill.get(key)
            if value and value not in terms:
                terms.append(value)

    role: JobSkillProfile | None = None
    role_key = gap_summary.get("role_key")
    if role_key:
        role = await db.scalar(
            select(JobSkillProfile).where(
                JobSkillProfile.role_key == role_key,
                JobSkillProfile.status == "ACTIVE",
            )
        )
    if not terms and role is not None:
        # 用户已补齐差距时，仍按目标岗位技能推荐相关资源
        terms = list(role.skills or [])
    terms = normalize_tags(terms)

    rows = list(
        (
            await db.scalars(
                select(LearningResource)
                .where(LearningResource.status == PUBLIC_STATUS)
                .order_by(
                    LearningResource.sort_weight.desc(),
                    LearningResource.created_at.desc(),
                )
            )
        ).all()
    )

    def _score(candidates: list[LearningResource], keywords: list[str]):
        scored: list[tuple[int, int, LearningResource, list[str]]] = []
        for resource in candidates:
            matched: list[str] = []
            total = 0
            for keyword in keywords:
                score = tag_score(keyword, resource.tags or [], resource.title)
                if score:
                    matched.append(keyword)
                    total += score
            if matched:
                scored.append((total, len(matched), resource, matched))
        scored.sort(
            key=lambda item: (item[0], item[1], item[2].sort_weight), reverse=True
        )
        return scored

    def _items(scored):
        return [
            {
                "resource": resource_payload(resource),
                "matched_skills": matched,
                "score": score,
            }
            for score, _, resource, matched in scored[:limit]
        ]

    scored = _score(rows, terms) if terms else []
    if scored:
        return {
            "plan": {
                "id": plan.id,
                "title": plan.title,
                "target_job_title": plan.target_job_title,
            },
            "reason": "MATCHED",
            "message": "已按岗位技能匹配学习资源",
            "direction_status": "MATCHED",
            "fallback": False,
            "items": _items(scored),
            "matched_skills": terms,
        }

    # 没有命中具体技能：退回该方向大类的通用基础资源，明确告知资源补充中
    fallback_terms = normalize_tags(
        (role.fallback_tags if role is not None else None)
        or gap_summary.get("fallback_tags")
        or DEFAULT_FALLBACK_TAGS
    )
    category = (role.category if role is not None else None) or gap_summary.get(
        "category"
    )
    candidates = [
        row for row in rows if not category or row.category == category
    ]
    fallback_scored = _score(candidates, fallback_terms)
    items = _items(fallback_scored)
    if not items:
        items = [
            {
                "resource": resource_payload(row),
                "matched_skills": [],
                "score": 0,
            }
            for row in candidates[:limit]
        ]
    if items:
        return {
            "plan": {
                "id": plan.id,
                "title": plan.title,
                "target_job_title": plan.target_job_title,
            },
            "reason": "DIRECTION_RESOURCES_PENDING",
            "message": "该方向资源补充中，先为你推荐通用基础资源",
            "direction_status": "RESOURCE_PENDING",
            "fallback": True,
            "items": items,
            "matched_skills": terms,
        }

    return {
        "plan": {
            "id": plan.id,
            "title": plan.title,
            "target_job_title": plan.target_job_title,
        },
        "reason": "NO_MATCH",
        "message": "暂无可用学习资源",
        "direction_status": "RESOURCE_PENDING",
        "fallback": False,
        "items": [],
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
        tags=normalize_tags(payload.tags),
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
        if field == "tags" and value is not None:
            value = normalize_tags(value)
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
    # 只做特征扫描，不改写正文：外部内容仍需管理员复核后才能发布
    scan = neutralize_untrusted(result.markdown[:4000], max_chars=4000)
    injection_flags = list(scan.flags)
    summary = f"参考链接导入 {result.url}"
    if injection_flags:
        summary += f"（命中特征：{','.join(injection_flags)}）"
    _audit(
        db,
        resource,
        actor_id=actor.id,
        action="URL_IMPORT",
        changed_fields=["created"],
        summary=summary[:500],
    )
    await db.commit()
    await db.refresh(resource)
    payload = resource_payload(resource, include_body=True)
    payload["preview_markdown"] = result.markdown[:4000]
    payload["injection_flags"] = injection_flags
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
