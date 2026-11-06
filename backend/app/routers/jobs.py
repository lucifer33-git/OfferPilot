"""岗位与公司接口。

鉴权：列表 / 详情 / 公司信息对访客开放（可选鉴权）；携带无效令牌仍返回 401。
筛选参数全部有上限：关键词 ≤ 64、分页 ≤ 100、技能最多 10 个。
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError, success
from app.db.session import get_db
from app.dependencies.auth import get_current_user_optional
from app.dependencies.pagination import PageParams
from app.models import User
from app.services import job as job_service

EducationRequired = Literal["ASSOCIATE", "BACHELOR", "MASTER", "DOCTOR", "UNLIMITED"]

router = APIRouter(prefix="/jobs", tags=["岗位"])
company_router = APIRouter(prefix="/companies", tags=["企业"])


@router.get("", summary="岗位检索（访客可读）")
async def list_jobs(
    page: PageParams = Depends(),
    q: str | None = Query(None, max_length=64, description="关键词：岗位名 / 企业名 / 技能"),
    industry_code: str | None = Query(None, max_length=128, description="行业 code，多值逗号分隔"),
    city: str | None = Query(None, max_length=128, description="城市，多值逗号分隔"),
    education_required: EducationRequired | None = Query(None, description="学历要求"),
    salary_min: int | None = Query(None, ge=0, le=1000000, description="期望薪资下限（元/月）"),
    salary_max: int | None = Query(None, ge=0, le=1000000, description="期望薪资上限（元/月）"),
    major: str | None = Query(None, max_length=64, description="专业 code 或名称"),
    skill: list[str] | None = Query(None, description="技能 code / 名称，可重复传"),
    gap_only: bool = Query(False, description="仅返回仍有缺口的岗位"),
    sort: str = Query(
        "-published_at",
        description="排序：-published_at / -salary_max / gap_count / competition_index",
    ),
    _: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    skills = [item for item in (skill or []) if item]
    if len(skills) > 10 or any(len(item) > 64 for item in skills):
        raise ApiError(40002, "技能筛选最多 10 个，且单个不超过 64 字符")
    data = await job_service.list_jobs(
        db,
        page=page.page,
        page_size=page.page_size,
        q=q,
        industry_code=industry_code,
        city=city,
        education_required=education_required,
        salary_min=salary_min,
        salary_max=salary_max,
        major=major,
        skills=skills,
        gap_only=gap_only,
        sort=sort,
    )
    return success(data)


@router.get("/{job_id}", summary="岗位详情（访客可读）")
async def get_job(
    job_id: str,
    _: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success({"job": await job_service.get_job(db, job_id)})


@company_router.get("/{company_id}", summary="企业信息（访客可读）")
async def get_company(
    company_id: str,
    _: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success({"company": await job_service.get_company(db, company_id)})
