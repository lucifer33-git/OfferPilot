"""画像服务：读取 / 更新画像，教育、项目、技能的增删改。

安全约束：
- 所有写入都以 `user_id` 为条件，查不到或不属于当前用户统一返回 404（10002），
  不区分“无权”与“不存在”，防资源枚举；
- 数量上限由服务层返回 409（10003），字段格式由 Pydantic 返回 422（10001）。
"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cities import validate_city
from app.core.config import settings
from app.core.errors import ApiError
from app.models import Education, ProjectExperience, StudentProfile, User, UserSkill
from app.schemas.profile import (
    EducationCreate,
    EducationUpdate,
    ProfileUpdate,
    ProjectCreate,
    ProjectUpdate,
    SkillsUpdate,
)
from app.services.quota import has_checked_in_today, quota_mode, resume_free_payload
from app.utils.context import iso_now
from app.utils.masking import mask_phone, mask_student_id

MAX_EDUCATIONS = 10
MAX_PROJECTS = 20
SKILL_LEVELS = ("BEGINNER", "INTERMEDIATE", "ADVANCED")


async def get_profile(db: AsyncSession, user_id: str) -> StudentProfile:
    """惰性创建：首次访问画像即建空行，避免所有读接口都要判空。"""
    profile = await db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    if profile is None:
        profile = StudentProfile(user_id=user_id, target_industries=[], target_job_titles=[])
        db.add(profile)
        await db.flush()
    return profile


async def _counts(db: AsyncSession, user_id: str) -> dict[str, int]:
    educations = await db.scalar(
        select(func.count()).select_from(Education).where(Education.user_id == user_id)
    )
    projects = await db.scalar(
        select(func.count())
        .select_from(ProjectExperience)
        .where(ProjectExperience.user_id == user_id)
    )
    skills = await db.scalar(
        select(func.count()).select_from(UserSkill).where(UserSkill.user_id == user_id)
    )
    return {
        "educations": educations or 0,
        "projects": projects or 0,
        "skills": skills or 0,
    }


def resolve_school_name(user: User | None, profile: StudentProfile | None) -> str:
    """对外展示的学校名：唯一权威来源是 `users.school_code`。

    - 邀请码注册写入的 `school_code` 映射为三校中文名（`SCHOOL_NAMES` 配置）；
    - `school_code` 为空或不在映射内时，才回退 `student_profiles.school`
      这一历史自由文本（列保留，仅作兜底，不再接受用户写入）。
    """
    code = ((user.school_code if user else None) or "").strip().upper()
    mapped = settings.school_name_map.get(code) if code else None
    if mapped:
        return mapped
    return ((profile.school if profile else None) or "").strip()


def _completeness(
    profile: StudentProfile, counts: dict[str, int], *, has_school: bool
) -> int:
    """0–100 的加权完整度；权重是产品口径，后续可挪到配置（TODO）。"""
    score = 0
    # 学校不再保存在画像里，按邀请码决定的 school_code 是否已就绪计分
    score += 10 if has_school else 0
    score += 10 if profile.major else 0
    score += 10 if profile.degree else 0
    score += 5 if profile.graduation_year else 0
    score += 10 if profile.city else 0
    score += 5 if profile.target_industries else 0
    score += 5 if profile.target_job_titles else 0
    score += 20 if counts["educations"] > 0 else 0
    score += 15 if counts["projects"] > 0 else 0
    score += 10 if counts["skills"] > 0 else 0
    return min(score, 100)


async def refresh_completeness(db: AsyncSession, user_id: str) -> int:
    profile = await get_profile(db, user_id)
    counts = await _counts(db, user_id)
    school_code = await db.scalar(select(User.school_code).where(User.id == user_id))
    profile.profile_completeness = _completeness(
        profile, counts, has_school=bool(school_code or profile.school)
    )
    return profile.profile_completeness


async def serialize_profile(db: AsyncSession, user: User) -> dict:
    """对外的 UserProfile：手机号脱敏，未建模字段显式给 null（稳定契约）。"""
    profile = await get_profile(db, user.id)
    counts = await _counts(db, user.id)
    profile.profile_completeness = _completeness(
        profile, counts, has_school=bool(user.school_code or profile.school)
    )
    skills = (
        await db.scalars(
            select(UserSkill).where(UserSkill.user_id == user.id).order_by(UserSkill.created_at)
        )
    ).all()
    return {
        "id": user.id,
        "phone": mask_phone(user.phone),
        "student_id": mask_student_id(user.student_id),
        "email": None,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "real_name": profile.real_name,
        "gender": profile.gender,
        # 学校由注册邀请码决定，users.school_code 为权威值；画像字段仅作历史兜底
        "school": resolve_school_name(user, profile),
        "school_code": user.school_code or profile.school_code,
        "major": profile.major,
        "degree": profile.degree,
        "graduation_year": profile.graduation_year,
        "city": profile.city,
        "target_industries": profile.target_industries or [],
        "target_job_titles": profile.target_job_titles or [],
        "skills": [{"name": item.skill_name, "level": item.level} for item in skills],
        "profile_completeness": profile.profile_completeness,
        "status": user.status,
        "role": user.role,
        "entitlement_type": user.entitlement_type,
        "quota_remaining": user.quota_remaining,
        # 简历额度展示口径：UNLIMITED / FREE_WINDOW / QUOTA；免费期内不要显示“已消耗”
        "resume_quota_mode": quota_mode(user),
        "resume_free": resume_free_payload(user),
        # 今日签到状态：按 Asia/Shanghai 自然日查 quota_check_ins，供个人中心按钮初始态
        "checked_in_today": await has_checked_in_today(db, user.id),
        "created_at": iso_now(user.created_at),
        "updated_at": iso_now(profile.updated_at),
    }


async def update_profile(db: AsyncSession, user: User, payload: ProfileUpdate) -> dict:
    data = payload.model_dump(exclude_unset=True)

    if "city" in data and data["city"] is not None:
        # 只接受内置城市名单中的名称；带「市」后缀会归一化为规范简称
        data["city"] = validate_city(data["city"])

    if "nickname" in data and data["nickname"] is not None:
        user.nickname = data["nickname"]
    if "avatar_object_key" in data:
        # 本期没有文件上传链路，对象键先原样落到 avatar_url；接入对象存储后换签名 URL
        user.avatar_url = data["avatar_object_key"]

    profile_keys = {
        "real_name",
        "gender",
        "major",
        "degree",
        "graduation_year",
        "city",
        "target_industries",
        "target_job_titles",
    }
    profile = await get_profile(db, user.id)
    for key in profile_keys & data.keys():
        setattr(profile, key, data[key])

    await refresh_completeness(db, user.id)
    await db.commit()
    await db.refresh(user)
    return await serialize_profile(db, user)


def _education_dict(item: Education) -> dict:
    return {
        "id": item.id,
        "school": item.school,
        "major": item.major,
        "degree": item.degree,
        "start_date": item.start_date.isoformat(),
        "end_date": item.end_date.isoformat() if item.end_date else None,
        "is_current": item.is_current,
        "gpa": item.gpa,
        "description": item.description,
        "created_at": iso_now(item.created_at),
        "updated_at": iso_now(item.updated_at),
    }


def _project_dict(item: ProjectExperience) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "role": item.role,
        "start_date": item.start_date.isoformat(),
        "end_date": item.end_date.isoformat() if item.end_date else None,
        "description": item.description,
        "tech_stack": item.tech_stack or [],
        "highlights": item.highlights or [],
        "link": item.link,
        "created_at": iso_now(item.created_at),
        "updated_at": iso_now(item.updated_at),
    }


async def list_educations(db: AsyncSession, user_id: str) -> list[dict]:
    items = (
        await db.scalars(
            select(Education)
            .where(Education.user_id == user_id)
            .order_by(Education.start_date.desc(), Education.created_at.desc())
        )
    ).all()
    return [_education_dict(item) for item in items]


async def create_education(db: AsyncSession, user_id: str, payload: EducationCreate) -> dict:
    count = await db.scalar(
        select(func.count()).select_from(Education).where(Education.user_id == user_id)
    )
    if (count or 0) >= MAX_EDUCATIONS:
        raise ApiError(10003, "教育经历最多 10 条")
    item = Education(user_id=user_id, **payload.model_dump())
    db.add(item)
    await db.flush()
    await refresh_completeness(db, user_id)
    await db.commit()
    await db.refresh(item)
    return _education_dict(item)


def _merge_education(item: Education, payload: EducationUpdate) -> EducationCreate:
    data = {
        "school": item.school,
        "major": item.major,
        "degree": item.degree,
        "start_date": item.start_date,
        "end_date": item.end_date,
        "is_current": item.is_current,
        "gpa": item.gpa,
        "description": item.description,
    }
    data.update(payload.model_dump(exclude_unset=True))
    return EducationCreate(**data)


async def _get_education(db: AsyncSession, user_id: str, education_id: str) -> Education:
    item = await db.scalar(
        select(Education).where(Education.id == education_id, Education.user_id == user_id)
    )
    if item is None:
        raise ApiError(10002, "教育经历不存在")
    return item


async def update_education(
    db: AsyncSession, user_id: str, education_id: str, payload: EducationUpdate
) -> dict:
    item = await _get_education(db, user_id, education_id)
    validated = _merge_education(item, payload)
    for key, value in validated.model_dump().items():
        setattr(item, key, value)
    await db.commit()
    await db.refresh(item)
    return _education_dict(item)


async def delete_education(db: AsyncSession, user_id: str, education_id: str) -> None:
    item = await _get_education(db, user_id, education_id)
    await db.delete(item)
    await refresh_completeness(db, user_id)
    await db.commit()


async def list_projects(db: AsyncSession, user_id: str) -> list[dict]:
    items = (
        await db.scalars(
            select(ProjectExperience)
            .where(ProjectExperience.user_id == user_id)
            .order_by(ProjectExperience.start_date.desc(), ProjectExperience.created_at.desc())
        )
    ).all()
    return [_project_dict(item) for item in items]


async def create_project(db: AsyncSession, user_id: str, payload: ProjectCreate) -> dict:
    count = await db.scalar(
        select(func.count())
        .select_from(ProjectExperience)
        .where(ProjectExperience.user_id == user_id)
    )
    if (count or 0) >= MAX_PROJECTS:
        raise ApiError(10003, "项目经验最多 20 条")
    item = ProjectExperience(user_id=user_id, **payload.model_dump())
    db.add(item)
    await db.flush()
    await refresh_completeness(db, user_id)
    await db.commit()
    await db.refresh(item)
    return _project_dict(item)


async def _get_project(db: AsyncSession, user_id: str, project_id: str) -> ProjectExperience:
    item = await db.scalar(
        select(ProjectExperience).where(
            ProjectExperience.id == project_id, ProjectExperience.user_id == user_id
        )
    )
    if item is None:
        raise ApiError(10002, "项目经验不存在")
    return item


def _merge_project(item: ProjectExperience, payload: ProjectUpdate) -> ProjectCreate:
    data = {
        "name": item.name,
        "role": item.role,
        "start_date": item.start_date,
        "end_date": item.end_date,
        "description": item.description,
        "tech_stack": item.tech_stack or [],
        "highlights": item.highlights or [],
        "link": item.link,
    }
    data.update(payload.model_dump(exclude_unset=True))
    return ProjectCreate(**data)


async def update_project(
    db: AsyncSession, user_id: str, project_id: str, payload: ProjectUpdate
) -> dict:
    item = await _get_project(db, user_id, project_id)
    validated = _merge_project(item, payload)
    for key, value in validated.model_dump().items():
        setattr(item, key, value)
    await db.commit()
    await db.refresh(item)
    return _project_dict(item)


async def delete_project(db: AsyncSession, user_id: str, project_id: str) -> None:
    item = await _get_project(db, user_id, project_id)
    await db.delete(item)
    await refresh_completeness(db, user_id)
    await db.commit()


async def replace_skills(db: AsyncSession, user_id: str, payload: SkillsUpdate) -> list[dict]:
    """覆盖式更新：先删后插，同一事务，避免出现中间态。"""
    names: list[str] = []
    for item in payload.skills:
        normalized = item.name.strip()
        if normalized in names:
            raise ApiError(10001, "技能名称重复", data={"field": "skills"})
        names.append(normalized)

    await db.execute(delete(UserSkill).where(UserSkill.user_id == user_id))
    for item, name in zip(payload.skills, names, strict=True):
        if item.level not in SKILL_LEVELS:
            raise ApiError(10001, "技能等级不合法")
        db.add(UserSkill(user_id=user_id, skill_code=None, skill_name=name, level=item.level))
    await db.flush()
    await refresh_completeness(db, user_id)
    await db.commit()
    return await _skills(db, user_id)


async def _skills(db: AsyncSession, user_id: str) -> list[dict]:
    items = (
        await db.scalars(
            select(UserSkill).where(UserSkill.user_id == user_id).order_by(UserSkill.created_at)
        )
    ).all()
    return [{"name": item.skill_name, "level": item.level} for item in items]


__all__ = [
    "MAX_EDUCATIONS",
    "MAX_PROJECTS",
    "SKILL_LEVELS",
    "create_education",
    "create_project",
    "delete_education",
    "delete_project",
    "get_profile",
    "list_educations",
    "list_projects",
    "refresh_completeness",
    "replace_skills",
    "resolve_school_name",
    "serialize_profile",
    "update_education",
    "update_profile",
    "update_project",
]
