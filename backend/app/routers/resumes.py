"""简历生成任务接口（LaTeX → PDF + .tex）。

鉴权：全部需要登录，任务与产物按 user_id 校验归属。
创建需要 `Idempotency-Key`；重复同键同参返回原任务，不重复扣额度。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.resume import ResumeCreate
from app.services import resume as resume_service

FileType = Literal["pdf", "tex"]

router = APIRouter(prefix="/resumes", tags=["简历"])


@router.post("", status_code=202, summary="创建简历生成任务（异步编译）")
async def create_resume_task(
    payload: ResumeCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=8,
        max_length=64,
        description="幂等键，UUID v4 或等长随机串",
    ),
):
    task, created = await resume_service.create_task(
        db, current_user, payload, idempotency_key
    )
    if created:
        # 响应先返回 QUEUED，编译在响应之后执行；前端轮询 poll_url
        background_tasks.add_task(resume_service.run_task, task.id)
    return success(
        resume_service.serialize_created(task, current_user),
        message="accepted",
        status_code=202,
    )


@router.get("/{task_id}", summary="查询简历任务状态")
async def get_resume_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"task": await resume_service.get_task(db, current_user.id, task_id)})


@router.get("/{task_id}/files/{file_type}", summary="下载简历产物（pdf / tex）")
async def download_resume_file(
    task_id: str,
    file_type: FileType,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    path, artifact = await resume_service.get_artifact(
        db, current_user.id, task_id, file_type.upper()
    )
    return FileResponse(
        path=Path(path),
        media_type=artifact.mime_type,
        filename=f"resume.{file_type}",
        headers={"Cache-Control": "private, no-store"},
    )
