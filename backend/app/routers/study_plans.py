"""学习规划接口：创建、列表、详情、任务状态更新。

鉴权：全部需要登录；计划与任务按 user_id / plan_id 双重校验归属，他人资源统一 404。
创建为异步任务：立即返回 202 与 GENERATING 计划，前端轮询详情；
同一用户已有生成中计划时复用原计划，不重复消耗 token。
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.pagination import PageParams
from app.models import User
from app.schemas.study_plan import StudyPlanCreate, StudyPlanTaskUpdate
from app.services import study_plan as study_service

PlanStatus = Literal["GENERATING", "ACTIVE", "FAILED", "ARCHIVED"]

router = APIRouter(prefix="/study-plans", tags=["学习规划"])


@router.post("", status_code=202, summary="创建学习规划（后台生成，轮询详情）")
async def create_plan(
    payload: StudyPlanCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan, created = await study_service.create_plan(db, current_user, payload)
    if created:
        # 生成在响应之后执行；前端按 plan.id 轮询详情
        background_tasks.add_task(study_service.run_plan_generation, plan["id"])
    return success(
        {"plan": plan, "in_progress": not created},
        message="accepted" if created else "generation_in_progress",
        status_code=202,
    )


@router.get("", summary="我的学习规划列表")
async def list_plans(
    page: PageParams = Depends(),
    status: PlanStatus | None = Query(None, description="ACTIVE / ARCHIVED"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await study_service.list_plans(
        db,
        current_user.id,
        page=page.page,
        page_size=page.page_size,
        status=status,
    )
    return success(data)


@router.get("/{plan_id}", summary="学习规划详情（含周任务）")
async def get_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"plan": await study_service.get_plan(db, current_user.id, plan_id)})


@router.patch("/{plan_id}/tasks/{task_id}", summary="更新学习任务状态")
async def update_task(
    plan_id: str,
    task_id: str,
    payload: StudyPlanTaskUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = await study_service.update_task_status(
        db, current_user.id, plan_id, task_id, payload.status
    )
    return success({"task": task})
