"""学习规划服务：规则化生成（岗位技能差距 → 周任务）。

AI 挂载：用户配置 BYOK 时走 `backend/ai/` 的 L2 真实调用；
未配置 / 调用失败时保留原规则任务，并在 `ai_trace` 记录可读降级原因。
"""

from __future__ import annotations

import logging
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.schemas import SkillGap
from app.core.config import settings
from app.core.errors import ApiError
from app.learning.taxonomy import normalize_tag
from app.models import (
    CATEGORY_COMPUTER,
    DimSkill,
    Job,
    JobSkill,
    LearningDemandFeedback,
    StudyPlan,
    StudyPlanTask,
    User,
    UserSkill,
)
from app.schemas.study_plan import StudyPlanCreate
from app.services import ai_generation, job_profiles
from app.services import profile as profile_service
from app.services.quota import consume_quota
from app.utils.context import iso_now, utcnow

logger = logging.getLogger("app.study_plan")

LEVEL_RANK = {"BEGINNER": 1, "INTERMEDIATE": 2, "ADVANCED": 3}
LEVEL_NAME = {1: "BEGINNER", 2: "INTERMEDIATE", 3: "ADVANCED"}
PRIORITY_BY_GAP = {3: "HIGH", 2: "MEDIUM", 1: "LOW"}


def _task_dict(item: StudyPlanTask) -> dict:
    return {
        "id": item.id,
        "week_index": item.week_index,
        "sort_order": item.sort_order,
        "title": item.title,
        "description": item.description,
        "skill_code": item.skill_code,
        "skill_name": item.skill_name,
        "required_level": item.required_level,
        "priority": item.priority,
        "status": item.status,
        "estimated_hours": item.estimated_hours,
        "completed_at": iso_now(item.completed_at) if item.completed_at else None,
        "created_at": iso_now(item.created_at),
        "updated_at": iso_now(item.updated_at),
    }


def _generation_flags(plan: StudyPlan) -> tuple[str, bool]:
    """对外统一标识：`generated_by` 只取 `model` / `template`。

    库内 `plan.generated_by` 仍保留 `llm` / `rule-based` 等内部值，
    统一值用于前端判断是否需要展示“模板生成”提示。
    """
    is_model = plan.generated_by in {"llm", "precomputed"}
    return ("model" if is_model else "template"), not is_model


def _plan_dict(plan: StudyPlan, tasks: list[StudyPlanTask]) -> dict:
    done = sum(1 for item in tasks if item.status == "DONE")
    total = len(tasks)
    generated_by, is_placeholder = _generation_flags(plan)
    return {
        "id": plan.id,
        "title": plan.title,
        "target_job_id": plan.target_job_id,
        "target_job_title": plan.target_job_title,
        "horizon_weeks": plan.horizon_weeks,
        "status": plan.status,
        "generated_by": generated_by,
        "is_placeholder": is_placeholder,
        "generator": {
            "mode": plan.generated_by,
            "source": "实时模型"
            if plan.generated_by in {"llm", "precomputed"}
            else "规则模板",
            "degraded": bool((plan.ai_trace or {}).get("degraded")),
            "degrade_reason": (plan.ai_trace or {}).get("degrade_reason_text"),
        },
        "gap_summary": plan.gap_summary or {},
        "ai_trace": plan.ai_trace,
        "progress": {
            "total": total,
            "done": done,
            "percent": round(done / total * 100) if total else 0,
        },
        "tasks": [_task_dict(item) for item in tasks],
        "created_at": iso_now(plan.created_at),
        "updated_at": iso_now(plan.updated_at),
    }


def _summary_dict(plan: StudyPlan, done: int, total: int) -> dict:
    generated_by, is_placeholder = _generation_flags(plan)
    return {
        "id": plan.id,
        "title": plan.title,
        "target_job_title": plan.target_job_title,
        "horizon_weeks": plan.horizon_weeks,
        "status": plan.status,
        "generated_by": generated_by,
        "is_placeholder": is_placeholder,
        "progress_percent": round(done / total * 100) if total else 0,
        "created_at": iso_now(plan.created_at),
    }


async def _target_job(
    db: AsyncSession,
    payload: StudyPlanCreate,
    fallback_titles: list[str],
) -> Job | None:
    if payload.target_job_id:
        job = await db.scalar(
            select(Job).where(
                Job.id == payload.target_job_id, Job.status == "PUBLISHED"
            )
        )
        if job is None:
            raise ApiError(40001)
        return job

    titles = [payload.target_job_title] if payload.target_job_title else fallback_titles
    for title in titles:
        job = await db.scalar(
            select(Job)
            .where(Job.status == "PUBLISHED", Job.title.ilike(f"%{title}%"))
            .order_by(Job.published_at.desc())
            .limit(1)
        )
        if job is not None:
            return job
    return None


async def _job_skills(db: AsyncSession, job_id: str) -> list[dict]:
    rows = await db.execute(
        select(JobSkill.skill_code, DimSkill.name, JobSkill.required_level)
        .join(DimSkill, DimSkill.code == JobSkill.skill_code)
        .where(JobSkill.job_id == job_id)
    )
    return [
        {"code": code, "name": name, "required_level": level}
        for code, name, level in rows
    ]


async def _user_skill_map(db: AsyncSession, user_id: str) -> dict[str, int]:
    rows = (
        await db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    result: dict[str, int] = {}
    for row in rows:
        rank = LEVEL_RANK.get(row.level, 0)
        if row.skill_code:
            result[f"code:{row.skill_code}"] = rank
        result[f"name:{normalize_tag(row.skill_name)}"] = rank
    return result


def _skill_gaps(job_skills: list[dict], user_skills: dict[str, int]) -> tuple[list[dict], int]:
    gaps: list[dict] = []
    matched = 0
    for skill in job_skills:
        name = normalize_tag(skill["name"])
        user_rank = user_skills.get(f"name:{name}", 0)
        if skill.get("code"):
            user_rank = max(user_rank, user_skills.get(f"code:{skill['code']}", 0))
        required = LEVEL_RANK.get(skill["required_level"], 2)
        if user_rank >= required:
            matched += 1
            continue
        gaps.append(
            {
                "skill_code": skill["code"],
                "skill_name": name,
                "required_level": skill["required_level"],
                "user_level": LEVEL_NAME.get(user_rank),
                "priority": PRIORITY_BY_GAP.get(required - user_rank, "MEDIUM"),
            }
        )
    gaps.sort(key=lambda item: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}[item["priority"]])
    return gaps, matched


def _merge_role_skills(
    job_skills: list[dict], role_skills: list[str] | None
) -> list[dict]:
    """岗位技能与角色通用技能合并：同名以岗位级 required_level / code 为准。"""
    merged: list[dict] = []
    seen: set[str] = set()
    for skill in job_skills:
        name = normalize_tag(skill["name"])
        key = name.casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append({**skill, "name": name})
    for raw in role_skills or []:
        name = normalize_tag(raw)
        key = name.casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append(
            {"code": None, "name": name, "required_level": "INTERMEDIATE"}
        )
    return merged


def _week(index: int, horizon: int) -> int:
    return min(index // 2 + 1, horizon)


def _build_tasks(
    gaps: list[dict],
    horizon_weeks: int,
) -> list[StudyPlanTask]:
    """规则化生成：每两周消化 1–2 个技能差距，剩余周期留给项目与投递。"""
    tasks: list[StudyPlanTask] = []
    for index, gap in enumerate(gaps[: max(settings.study_plan_max_tasks - 1, 0)]):
        hours = 6 if gap["priority"] == "HIGH" else 4
        target = gap["required_level"]
        current = gap["user_level"] or "未掌握"
        tasks.append(
            StudyPlanTask(
                week_index=_week(index, horizon_weeks),
                sort_order=len(tasks),
                title=f"补齐 {gap['skill_name']}",
                description=(
                    f"当前水平：{current}；目标水平：{target}。"
                    "完成 1 个可展示练习并记录产出到项目经历。"
                ),
                skill_code=gap["skill_code"],
                skill_name=gap["skill_name"],
                required_level=target,
                priority=gap["priority"],
                estimated_hours=hours,
            )
        )

    recap = StudyPlanTask(
        week_index=horizon_weeks,
        sort_order=len(tasks),
        title="项目复盘与量化改写",
        description="把项目成果改写为可量化指标（性能 / 用户量 / 提效比例），同步更新简历。",
        priority="MEDIUM",
        estimated_hours=4,
    )
    tasks.append(recap)
    return tasks[: settings.study_plan_max_tasks]


def _parse_week_start(week_range: str) -> int:
    """从「第 1–2 周」「W1-W2」等描述中取起始周；解析失败按第 1 周处理。"""
    numbers = re.findall(r"\d+", week_range or "")
    if not numbers:
        return 1
    try:
        return max(1, int(numbers[0]))
    except ValueError:
        return 1


def _tasks_from_draft(
    draft, gaps: list[dict], horizon_weeks: int
) -> list[StudyPlanTask]:
    """把 AI 学习规划草稿映射为库内任务；技能编码/优先级回填自真实差距。"""
    gap_by_name = {gap["skill_name"]: gap for gap in gaps}
    tasks: list[StudyPlanTask] = []
    for phase in draft.phases:
        week_index = min(_parse_week_start(phase.week_range), horizon_weeks)
        for item in phase.tasks:
            gap = gap_by_name.get(item.skill)
            tasks.append(
                StudyPlanTask(
                    week_index=week_index,
                    sort_order=len(tasks),
                    title=item.title[:120],
                    description=item.success_criteria,
                    skill_code=gap["skill_code"] if gap else None,
                    skill_name=item.skill[:64],
                    required_level=gap["required_level"] if gap else None,
                    priority=gap["priority"] if gap else "MEDIUM",
                    estimated_hours=max(1, min(item.estimated_hours, 40)),
                )
            )
            if len(tasks) >= settings.study_plan_max_tasks:
                return tasks
    return tasks


async def _generate_tasks(
    db: AsyncSession,
    user: User,
    profile: dict,
    job: Job | None,
    payload: StudyPlanCreate,
    gaps: list[dict],
) -> tuple[list[StudyPlanTask], str, dict | None]:
    """优先走 BYOK 真实模型；未配置或失败时回退规则任务。"""
    pipeline, reason = await ai_generation.create_pipeline(db, user.id)
    if pipeline is None:
        return (
            _build_tasks(gaps, payload.horizon_weeks),
            "rule-based",
            ai_generation.rule_trace(reason, settings.report_model_name),
        )

    target_title = (
        job.title
        if job
        else (
            payload.target_job_title
            or (profile["target_job_titles"][0] if profile["target_job_titles"] else "")
        )
    )
    try:
        facts = await ai_generation.build_profile_facts(db, user)
        known_gaps = [
            SkillGap(
                skill_name=gap["skill_name"],
                required_level=gap["required_level"],
                user_level=gap["user_level"],
                priority=gap["priority"],
            )
            for gap in gaps[:8]
        ]
        outcome = await pipeline.generate_learning_plan(
            profile=facts,
            target_title=target_title,
            weeks=payload.horizon_weeks,
            resources=(),
            known_gaps=known_gaps or None,
            user_id=user.id,
        )
    except Exception:
        logger.exception("学习规划 AI 编排调用失败 user_id=%s", user.id)
        return (
            _build_tasks(gaps, payload.horizon_weeks),
            "rule-based",
            ai_generation.rule_trace("pipeline_error", settings.report_model_name),
        )

    trace = ai_generation.outcome_trace(outcome)
    if outcome.source_tier in {"llm", "precomputed"}:
        tasks = _tasks_from_draft(outcome.content, gaps, payload.horizon_weeks)
        if tasks:
            await ai_generation.record_usage_if_llm(db, user.id, outcome)
            return tasks, "llm", trace

    # 模型调用失败 / 输出不可用：保留规则任务，trace 中带可读原因
    return _build_tasks(gaps, payload.horizon_weeks), "rule-based", trace


async def create_plan(
    db: AsyncSession, user: User, payload: StudyPlanCreate
) -> dict:
    profile = await profile_service.serialize_profile(db, user)
    job = await _target_job(db, payload, profile["target_job_titles"] or [])
    titles = [
        payload.target_job_title or "",
        job.title if job else "",
        *(profile["target_job_titles"] or []),
    ]
    role = await job_profiles.resolve_role(db, titles)
    job_skills = await _job_skills(db, job.id) if job else []
    skills = _merge_role_skills(job_skills, role.skills if role else None)
    gaps, matched = _skill_gaps(skills, await _user_skill_map(db, user.id))

    requested_title = (
        (payload.target_job_title or "").strip()
        or (job.title if job else "")
        or (role.role_name if role else "")
        or (profile["target_job_titles"][0] if profile["target_job_titles"] else "")
    )
    direction_status = "MATCHED" if role else "RESOURCE_PENDING"

    horizon = payload.horizon_weeks
    if job:
        plan_title = f"{job.title} · {horizon} 周学习规划"
    elif role:
        plan_title = f"{role.role_name} · {horizon} 周学习规划"
    else:
        plan_title = f"求职能力提升计划 · {horizon} 周"

    gap_summary = {
        "matched": matched,
        "total": len(skills),
        "gap_count": len(gaps),
        "skills": gaps[:10],
        "profile_completeness": profile["profile_completeness"],
        "focus": payload.focus,
        "role_key": role.role_key if role else None,
        "role_name": role.role_name if role else None,
        "direction_status": direction_status,
        "category": role.category if role else CATEGORY_COMPUTER,
        "fallback_tags": job_profiles.fallback_tags_for(role),
        "requested_job_title": requested_title,
    }

    plan = StudyPlan(
        user_id=user.id,
        title=plan_title,
        target_job_id=job.id if job else None,
        target_job_title=requested_title,
        horizon_weeks=horizon,
        status="ACTIVE",
        generated_by="rule-based",
        gap_summary=gap_summary,
        ai_trace=None,
    )
    db.add(plan)

    if requested_title:
        detected = (
            role.skills if role is not None else [item["name"] for item in skills]
        )
        db.add(
            LearningDemandFeedback(
                user_id=user.id,
                target_job_title=requested_title[:128],
                role_key=role.role_key if role else None,
                role_name=role.role_name if role else None,
                direction_status=direction_status,
                detected_skills=job_profiles.normalize_skill_names(detected),
                source="STUDY_PLAN",
            )
        )

    await db.flush()

    tasks, generated_by, ai_trace = await _generate_tasks(
        db, user, profile, job, payload, gaps
    )
    plan.generated_by = generated_by
    plan.ai_trace = ai_trace
    for task in tasks:
        task.plan_id = plan.id
        db.add(task)

    # 未定口径：学习规划是否扣额度，默认不扣（TODO：产品确认后打开配置）
    if settings.study_plan_consume_quota:
        await consume_quota(db, user)

    await db.commit()
    await db.refresh(plan)
    for task in tasks:
        await db.refresh(task)
    return _plan_dict(plan, tasks)


async def list_plans(
    db: AsyncSession, user_id: str, *, page: int, page_size: int, status: str | None = None
) -> dict:
    conditions = [StudyPlan.user_id == user_id]
    if status:
        conditions.append(StudyPlan.status == status)
    total = (await db.scalar(select(func.count()).select_from(StudyPlan).where(*conditions))) or 0
    plans = (
        await db.scalars(
            select(StudyPlan)
            .where(*conditions)
            .order_by(StudyPlan.created_at.desc(), StudyPlan.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    items: list[dict] = []
    if plans:
        plan_ids = [item.id for item in plans]
        rows = await db.execute(
            select(StudyPlanTask.plan_id, StudyPlanTask.status)
            .where(StudyPlanTask.plan_id.in_(plan_ids))
        )
        counters: dict[str, list[int]] = {}
        for plan_id, task_status in rows:
            bucket = counters.setdefault(plan_id, [0, 0])
            bucket[1] += 1
            if task_status == "DONE":
                bucket[0] += 1
        items = [
            _summary_dict(item, *counters.get(item.id, [0, 0])) for item in plans
        ]

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def _get_plan(db: AsyncSession, user_id: str, plan_id: str) -> StudyPlan:
    plan = await db.scalar(
        select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.user_id == user_id)
    )
    if plan is None:
        raise ApiError(10002, "学习规划不存在")
    return plan


async def get_plan(db: AsyncSession, user_id: str, plan_id: str) -> dict:
    plan = await _get_plan(db, user_id, plan_id)
    tasks = list(
        (
            await db.scalars(
                select(StudyPlanTask)
                .where(StudyPlanTask.plan_id == plan.id)
                .order_by(StudyPlanTask.week_index, StudyPlanTask.sort_order)
            )
        ).all()
    )
    return _plan_dict(plan, tasks)


async def update_task_status(
    db: AsyncSession,
    user_id: str,
    plan_id: str,
    task_id: str,
    status: str,
) -> dict:
    plan = await _get_plan(db, user_id, plan_id)
    task = await db.scalar(
        select(StudyPlanTask).where(
            StudyPlanTask.id == task_id, StudyPlanTask.plan_id == plan.id
        )
    )
    if task is None:
        raise ApiError(10002, "学习任务不存在")
    task.status = status
    task.completed_at = utcnow() if status == "DONE" else None
    await db.commit()
    await db.refresh(task)
    return _task_dict(task)


__all__ = [
    "create_plan",
    "get_plan",
    "list_plans",
    "update_task_status",
]
