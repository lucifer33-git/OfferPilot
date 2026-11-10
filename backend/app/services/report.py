"""求职报告服务：同步生成骨架（P2 最小闭环）。

**后续替换点**：`generate_content` 目前是确定性规则打分，接入 LangChain 后应替换为
异步任务（PENDING → RUNNING → SUCCEEDED），本文件的调用边界保持不变：
1. 校验资料与目标岗位；
2. 冻结 `data_snapshots`；
3. 生成 `content` JSON；
4. 写回状态与过期时间。

未定业务规则（配额、同目标并行任务）不写死：
- 当日次数上限未冻结，暂不校验（保留 50005 错误码）；
- 同目标 RUNNING 去重依赖异步队列，同步骨架下不会出现 RUNNING 记录。
"""

from __future__ import annotations

import hashlib
import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import (
    DataSnapshot,
    DimSkill,
    Education,
    Job,
    JobSkill,
    ProjectExperience,
    Report,
    User,
    UserSkill,
)
from app.schemas.report import ReportCreate
from app.services import ai_generation
from app.services import job as job_service
from app.services.profile import serialize_profile
from app.services.quota import consume_quota
from app.utils.context import iso_now, utcnow

logger = logging.getLogger("app.report")

LEVEL_RANK = {"BEGINNER": 1, "INTERMEDIATE": 2, "ADVANCED": 3}
LEVEL_LABEL = {"BEGINNER": "了解", "INTERMEDIATE": "掌握", "ADVANCED": "熟练"}
PRIORITY_BY_RANK = {3: "LOW", 2: "MEDIUM", 1: "HIGH"}


def _generation_flags(report: Report) -> tuple[str, bool]:
    """统一对外标识：`generated_by` 只取 `model` / `template`。

    报告内容里的 `ai_trace.source_tier` 是内部追溯值；对外统一转换为
    `model`（真实模型或预生成）和 `template`（规则模板兜底）。
    `content.is_placeholder` 若存在则优先采用，避免历史数据口径不一致。
    """
    content = report.content or {}
    trace = content.get("ai_trace") or {}
    generated_by = (
        "model" if trace.get("source_tier") in {"llm", "precomputed"} else "template"
    )
    placeholder = content.get("is_placeholder")
    if placeholder is None:
        placeholder = generated_by == "template"
    return generated_by, bool(placeholder)


def _report_dict(report: Report, *, include_content: bool = True) -> dict:
    trace = (report.content or {}).get("ai_trace") or {}
    generated_by, is_placeholder = _generation_flags(report)
    source = {
        "llm": "实时模型",
        "precomputed": "预生成",
        "template": "规则模板",
        "rule": "规则模板",
    }.get(trace.get("source_tier"), "规则模板")
    payload = {
        "id": report.id,
        "status": report.status,
        "target_job_id": report.target_job_id,
        "target_job_title": report.target_job_title,
        "match_score": report.match_score,
        "model": report.model,
        "generated_by": generated_by,
        "is_placeholder": is_placeholder,
        "generator": {
            "mode": report.model,
            "source": source,
            "degraded": bool(trace.get("degraded")),
            "degrade_reason": trace.get("degrade_reason_text")
            or trace.get("degrade_reason"),
        },
        "error": report.error,
        "generated_at": iso_now(report.generated_at) if report.generated_at else None,
        "expires_at": iso_now(report.expires_at) if report.expires_at else None,
        "created_at": iso_now(report.created_at),
    }
    if include_content:
        payload["content"] = report.content
    return payload


def _summary_dict(report: Report) -> dict:
    generated_by, is_placeholder = _generation_flags(report)
    return {
        "id": report.id,
        "status": report.status,
        "target_job_title": report.target_job_title,
        "match_score": report.match_score,
        "generated_by": generated_by,
        "is_placeholder": is_placeholder,
        "generated_at": iso_now(report.generated_at) if report.generated_at else None,
        "created_at": iso_now(report.created_at),
    }


async def _job_skill_rows(db: AsyncSession, job_id: str) -> list[dict]:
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
        result[f"name:{row.skill_name}"] = rank
    return result


def _skill_gaps(job_skills: list[dict], user_skills: dict[str, int]) -> tuple[list[dict], int]:
    gaps: list[dict] = []
    matched = 0
    for skill in job_skills:
        user_rank = max(
            user_skills.get(f"code:{skill['code']}", 0),
            user_skills.get(f"name:{skill['name']}", 0),
        )
        required = LEVEL_RANK.get(skill["required_level"], 2)
        if user_rank >= required:
            matched += 1
            continue
        gaps.append(
            {
                "skill_code": skill["code"],
                "skill_name": skill["name"],
                "required_level": skill["required_level"],
                "user_level": next(
                    (level for level, rank in LEVEL_RANK.items() if rank == user_rank),
                    None,
                ),
                "priority": PRIORITY_BY_RANK.get(required - user_rank, "MEDIUM"),
            }
        )
    gaps.sort(key=lambda item: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(item["priority"], 3))
    return gaps, matched


async def _salary_insight(db: AsyncSession, city: str, title: str) -> dict:
    rows = await db.execute(
        select(Job.salary_min, Job.salary_max).where(
            Job.status == "PUBLISHED",
            Job.city == city,
            Job.title.ilike(f"%{title}%"),
        )
    )
    # 公开岗位薪资普遍缺失：跳过未披露薪资的样本，避免 None 参与运算导致报告生成 50003
    samples = sorted(
        (low + high) / 2 for low, high in rows if low is not None and high is not None
    )
    if not samples:
        return {"city": city, "min": None, "p50": None, "max": None, "sample_size": 0}
    middle = samples[len(samples) // 2]
    return {
        "city": city,
        "min": round(samples[0]),
        "p50": round(middle),
        "max": round(samples[-1]),
        "sample_size": len(samples),
    }


def _snapshot_hash(payload: dict) -> str:
    raw = repr(sorted(payload.items())).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


async def _build_content(
    db: AsyncSession,
    user: User,
    job: Job | None,
    target_title: str,
    focus: list[str],
) -> tuple[dict, int, str]:
    profile = await serialize_profile(db, user)
    user_skills = await _user_skill_map(db, user.id)

    job_skills = await _job_skill_rows(db, job.id) if job else []
    gaps, matched = _skill_gaps(job_skills, user_skills)
    if job_skills:
        match_score = round(matched / len(job_skills) * 100)
    else:
        match_score = int(profile["profile_completeness"] * 0.8)

    dimensions = [
        {
            "name": "专业技能",
            "score": match_score if job_skills else min(match_score, 60),
            "comment": (
                f"命中 {matched}/{len(job_skills)} 项硬性技能"
                if job_skills
                else "暂无可对比的岗位技能样本，按资料完整度估算"
            ),
        },
        {
            "name": "项目经历",
            "score": min(30 + 70 * (1 if profile["profile_completeness"] >= 60 else 0), 100),
            "comment": "项目经历将用于简历与面试追问，建议补充量化成果",
        },
        {
            "name": "资料完整度",
            "score": profile["profile_completeness"],
            "comment": f"当前完整度 {profile['profile_completeness']}/100",
        },
    ]

    recommended, reasons = await job_service.recommended_jobs(db, user, 3)
    recommended_jobs = [
        {
            "job_id": item["id"],
            "title": item["title"],
            "company_name": item["company_name"],
            "city": item["city"],
            "match_reason": reasons.get(item["id"], "按发布时间推荐"),
        }
        for item in recommended
    ]

    action_plan: list[dict] = []
    if gaps:
        action_plan.append(
            {
                "phase": "第 1–2 周",
                "actions": [
                    f"补齐 {gap['skill_name']}"
                    f"（目标 {LEVEL_LABEL.get(gap['required_level'], '掌握')}）"
                    for gap in gaps[:3]
                ],
            }
        )
    action_plan.append(
        {
            "phase": "第 3–4 周",
            "actions": ["把项目成果改写为可量化指标（性能 / 用户量 / 提效比例）"],
        }
    )

    salary_insight = await _salary_insight(
        db, job.city if job else (profile["city"] or "全国"), target_title
    )

    risk_notes: list[str] = []
    if job is not None:
        competition = job_service._competition_index(job)
        if competition > 2:
            risk_notes.append(f"目标岗位竞争指数 {competition:.2f}，建议同时准备第二志愿")
        if job.headcount > 0 and job.hired_count >= job.headcount:
            risk_notes.append("该岗位需求已基本满足，投递前先确认是否仍在招聘")

    skill_hit_text = (
        f"目标岗位技能命中 {matched}/{len(job_skills)}"
        if job_skills
        else "目标岗位暂无可对比的技能样本"
    )
    summary = (
        f"面向「{target_title}」的求职定位：资料完整度 {profile['profile_completeness']}/100，"
        f"{skill_hit_text}。"
    )
    content = {
        "summary": summary,
        "match_score": match_score,
        "dimensions": dimensions,
        "skill_gaps": gaps,
        "recommended_jobs": recommended_jobs,
        "action_plan": action_plan,
        "salary_insight": salary_insight,
        "risk_notes": risk_notes,
    }
    return await _apply_ai_report(
        db,
        user,
        job,
        profile,
        target_title,
        focus,
        content,
        match_score,
    )


def _merge_report_content(base: dict, draft) -> dict:
    """用 AI 报告草稿覆盖叙述类字段，保留库内推荐的岗位列表。"""
    merged = dict(base)
    merged["summary"] = draft.summary
    merged["match_score"] = draft.match_score
    merged["dimensions"] = [item.model_dump() for item in draft.dimensions]
    code_by_name = {
        item.get("skill_name"): item.get("skill_code") for item in base.get("skill_gaps", [])
    }
    merged["skill_gaps"] = [
        {**item.model_dump(), "skill_code": code_by_name.get(item.skill_name)}
        for item in draft.skill_gaps
    ]
    merged["action_plan"] = [item.model_dump() for item in draft.action_plan]
    merged["salary_insight"] = draft.salary_insight.model_dump()
    merged["risk_notes"] = list(draft.risk_notes)
    merged["citations"] = [item.model_dump() for item in draft.citations]
    merged["is_placeholder"] = draft.is_placeholder
    return merged


async def _apply_ai_report(
    db: AsyncSession,
    user: User,
    job: Job | None,
    profile: dict,
    target_title: str,
    focus: list[str],
    content: dict,
    match_score: int,
) -> tuple[dict, int, str]:
    """配置了 BYOK 时走 L2 真实调用；任何失败都保留规则正文并记录可读原因。"""
    pipeline, reason = await ai_generation.create_pipeline(db, user.id)
    if pipeline is None:
        content["ai_trace"] = ai_generation.rule_trace(reason, settings.report_model_name)
        return content, match_score, settings.report_model_name

    try:
        facts = await ai_generation.build_profile_facts(db, user)
        outcome = await pipeline.generate_report(
            profile=facts,
            target_title=target_title,
            city=job.city if job else (profile["city"] or None),
            focus=focus,
            user_id=user.id,
        )
    except Exception:
        # 记录服务端堆栈用于排障，但前端只会拿到规则降级结果
        logger.exception("报告 AI 编排调用失败 user_id=%s", user.id)
        content["ai_trace"] = ai_generation.rule_trace("pipeline_error", settings.report_model_name)
        return content, match_score, settings.report_model_name

    trace = ai_generation.outcome_trace(outcome)
    if outcome.source_tier in {"llm", "precomputed"}:
        merged = _merge_report_content(content, outcome.content)
        merged["ai_trace"] = trace
        await ai_generation.record_usage_if_llm(db, user.id, outcome)
        return merged, outcome.content.match_score, outcome.model_id[:64]

    # 配置了 key 但模型超时 / 输出校验失败：保留规则正文，trace 中带可读原因
    content["ai_trace"] = trace
    return content, match_score, settings.report_model_name


async def create_report(
    db: AsyncSession,
    user: User,
    payload: ReportCreate,
    idempotency_key: str,
) -> tuple[Report, bool]:
    """返回 (报告, 是否新建)。同步骨架：返回时通常已是 SUCCEEDED。"""
    existing = await db.scalar(
        select(Report).where(
            Report.user_id == user.id, Report.idempotency_key == idempotency_key
        )
    )
    if existing is not None:
        # 客户端未显式传 target_job_id（按岗位名称生成）时，历史报告里的
        # target_job_id 可能来自自动匹配的样本，不能作为「不是同一请求」的判据。
        same_job = (
            payload.target_job_id is None
            or existing.target_job_id == payload.target_job_id
        )
        same_request = (
            same_job
            and existing.target_job_title == (payload.target_job_title or existing.target_job_title)
            and (existing.focus or []) == payload.focus
        )
        if not same_request:
            raise ApiError(10005)
        return existing, False

    job: Job | None = None
    if payload.target_job_id:
        job = await db.scalar(
            select(Job).where(Job.id == payload.target_job_id, Job.status == "PUBLISHED")
        )
        if job is None:
            raise ApiError(40001)
        target_title = job.title
    else:
        target_title = payload.target_job_title or ""
        # 向导只提交岗位名称（前端没有岗位选择接口）。这里按名称匹配一条在招岗位样本，
        # 否则技能命中恒为 0/0，报告还会出现“尚未选择目标岗位”与用户输入互相矛盾的说法。
        if target_title:
            job = await db.scalar(
                select(Job)
                .where(Job.status == "PUBLISHED", Job.title.ilike(f"%{target_title}%"))
                .order_by(Job.published_at.desc())
                .limit(1)
            )

    if settings.report_require_education:
        educations = await db.scalar(
            select(func.count()).select_from(Education).where(Education.user_id == user.id)
        )
        if (educations or 0) < 1:
            raise ApiError(50004, "至少填写 1 条教育经历后才能生成报告")
    if settings.report_require_project:
        projects = await db.scalar(
            select(func.count())
            .select_from(ProjectExperience)
            .where(ProjectExperience.user_id == user.id)
        )
        if (projects or 0) < 1:
            raise ApiError(50004, "至少填写 1 条项目经历后才能生成报告")

    snapshot_payload = {
        "schema_version": "v1",
        "user_id": user.id,
        "target_job_id": job.id if job else None,
        "target_job_title": target_title,
        "focus": payload.focus,
        "frozen_at": utcnow().isoformat(),
        "job": await job_service.serialize_jobs(db, [job]) if job else None,
    }
    snapshot_payload["snapshot_hash"] = _snapshot_hash(snapshot_payload)

    now = utcnow()
    snapshot = DataSnapshot(
        user_id=user.id,
        schema_version="v1",
        payload=snapshot_payload,
        created_at=now,
    )
    report = Report(
        user_id=user.id,
        status="PENDING",
        # 只有用户显式选择岗位时才落 target_job_id；按名称自动匹配到的样本
        # 仅写入 snapshot_payload，避免污染幂等判定与报告语义。
        target_job_id=job.id if payload.target_job_id else None,
        target_job_title=target_title,
        focus=payload.focus,
        model=settings.report_model_name,
        idempotency_key=idempotency_key,
    )
    db.add(snapshot)
    db.add(report)
    await db.flush()
    report.data_snapshot_id = snapshot.id

    try:
        content, match_score, model_name = await _build_content(
            db, user, job, target_title, payload.focus
        )
    except Exception as exc:  # 生成失败要留痕，便于用户重试与排障
        report.status = "FAILED"
        report.error = {
            "code": "GEN_FAILED",
            "message": "报告生成失败，请稍后重试",
            "retryable": True,
        }
        await db.commit()
        raise ApiError(50003) from exc

    report.status = "SUCCEEDED"
    report.content = content
    report.match_score = match_score
    report.model = model_name
    report.generated_at = now
    report.expires_at = now + timedelta(days=settings.report_ttl_days)
    await consume_quota(db, user)
    await db.commit()
    await db.refresh(report)
    await db.refresh(user)
    return report, True


def create_accepted_payload(report: Report, user: User) -> dict:
    return {
        "task_id": report.id,
        "report_id": report.id,
        "status": report.status,
        "poll_after_seconds": 2,
        "poll_url": f"{settings.api_v1_prefix}/reports/{report.id}",
        "quota_remaining": user.quota_remaining,
    }


async def list_reports(
    db: AsyncSession,
    user_id: str,
    *,
    status: str | None,
    page: int,
    page_size: int,
) -> dict:
    conditions = [Report.user_id == user_id]
    if status:
        conditions.append(Report.status == status)
    total = (await db.scalar(select(func.count()).select_from(Report).where(*conditions))) or 0
    items = (
        await db.scalars(
            select(Report)
            .where(*conditions)
            .order_by(Report.created_at.desc(), Report.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return {
        "items": [_summary_dict(item) for item in items],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def get_report(db: AsyncSession, user_id: str, report_id: str) -> dict:
    report = await db.scalar(
        select(Report).where(Report.id == report_id, Report.user_id == user_id)
    )
    if report is None:
        raise ApiError(50001)
    return _report_dict(report)


async def delete_report(db: AsyncSession, user_id: str, report_id: str) -> None:
    report = await db.scalar(
        select(Report).where(Report.id == report_id, Report.user_id == user_id)
    )
    if report is None:
        raise ApiError(50001)
    if report.status in {"PENDING", "RUNNING"}:
        raise ApiError(10003, "报告生成中，暂不可删除")
    await db.delete(report)
    await db.commit()
