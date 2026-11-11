"""用户资料接口：画像读写、教育 / 项目经历、技能维护。

鉴权：全部需要 Bearer；路径不出现 user_id，只能操作自己的数据；
查询他人资源统一 404（不区分“无权”与“不存在”）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.auth import PasswordChangeRequest
from app.schemas.profile import (
    EducationCreate,
    EducationUpdate,
    ProfileUpdate,
    ProjectCreate,
    ProjectUpdate,
    SkillsUpdate,
)
from app.services import auth as auth_service
from app.services import profile as profile_service
from app.services.quota import check_in as quota_check_in
from app.services.quota import get_quota
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/users/me", tags=["用户"])


@router.get("", summary="获取当前用户资料")
async def read_current_user(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"user": await profile_service.serialize_profile(db, current_user)})


@router.patch("", summary="更新当前用户资料")
async def update_current_user(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"user": await profile_service.update_profile(db, current_user, payload)})


@router.put("/password", summary="修改密码（成功后全部会话失效）")
async def change_current_user_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    client = request.client
    client_ip = resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )
    return success(
        await auth_service.change_password(
            db,
            current_user,
            old_password=payload.old_password,
            new_password=payload.new_password,
            client_ip=client_ip,
        )
    )


# ---------------------------------------------------------------- 教育经历


@router.get("/educations", summary="教育经历列表")
async def list_educations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"items": await profile_service.list_educations(db, current_user.id)})


@router.post("/educations", status_code=201, summary="新增教育经历")
async def create_education(
    payload: EducationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await profile_service.create_education(db, current_user.id, payload)
    return success({"education": item}, message="created", status_code=201)


@router.patch("/educations/{education_id}", summary="更新教育经历")
async def update_education(
    education_id: str,
    payload: EducationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await profile_service.update_education(db, current_user.id, education_id, payload)
    return success({"education": item})


@router.delete("/educations/{education_id}", status_code=204, summary="删除教育经历")
async def delete_education(
    education_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await profile_service.delete_education(db, current_user.id, education_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- 项目经验


@router.get("/projects", summary="项目经验列表")
async def list_projects(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"items": await profile_service.list_projects(db, current_user.id)})


@router.post("/projects", status_code=201, summary="新增项目经验")
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await profile_service.create_project(db, current_user.id, payload)
    return success({"project": item}, message="created", status_code=201)


@router.patch("/projects/{project_id}", summary="更新项目经验")
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await profile_service.update_project(db, current_user.id, project_id, payload)
    return success({"project": item})


@router.delete("/projects/{project_id}", status_code=204, summary="删除项目经验")
async def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await profile_service.delete_project(db, current_user.id, project_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- 技能


@router.get("/quota", summary="查询我的额度")
async def read_quota(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"quota": await get_quota(db, current_user.id)})


@router.post("/quota/check-in", summary="每日签到领取简历额度")
async def check_in_quota(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """免费窗口外每天可签到一次；同日重复签到幂等返回首次结果。"""
    return success({"check_in": await quota_check_in(db, current_user)})


@router.put("/skills", summary="覆盖式更新技能")
async def update_skills(
    payload: SkillsUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"skills": await profile_service.replace_skills(db, current_user.id, payload)})
