"""技能 API：把简历生成、诊断报告、岗位前沿抓取封装为稳定的对外接口。

与既有接口的关系（不另起一套）：
- `POST /skill/resumes` 复用 `app.services.resume.create_task`，幂等与额度规则不变；
- `POST /skill/reports` 复用 `app.services.report.create_report`；
- `POST /skill/job-frontier/refresh` 复用 `scripts/` 下的采集、标准化、聚合与入库脚本，
  此前这两个数据管道只有命令行入口。

鉴权：简历与报告需要登录；抓取属于运维动作，仅管理员可触发。
说明文档见仓库根目录 `SKILL/SKILL.md`。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError, success
from app.db.session import get_db
from app.dependencies.auth import get_current_user, require_admin
from app.models import User
from app.schemas.report import ReportCreate
from app.schemas.resume import ResumeCreate
from app.schemas.skill import JobFrontierRefreshRequest
from app.services import report as report_service
from app.services import resume as resume_service
from app.services import skill as skill_service

FileType = Literal["pdf", "tex"]

router = APIRouter(prefix="/skill", tags=["技能 API"])

CAPABILITIES = (
    {
        "id": "resume-generation",
        "name": "简历生成",
        "method": "POST",
        "path": f"{settings.api_v1_prefix}/skill/resumes",
        "auth": "user",
        "async": True,
        "poll_path": f"{settings.api_v1_prefix}/skill/resumes/{{task_id}}",
    },
    {
        "id": "diagnosis-report",
        "name": "诊断报告",
        "method": "POST",
        "path": f"{settings.api_v1_prefix}/skill/reports",
        "auth": "user",
        "async": False,
        "poll_path": f"{settings.api_v1_prefix}/skill/reports/{{report_id}}",
    },
    {
        "id": "job-frontier-refresh",
        "name": "自动化抓取岗位前沿",
        "method": "POST",
        "path": f"{settings.api_v1_prefix}/skill/job-frontier/refresh",
        "auth": "admin",
        "async": True,
        "poll_path": f"{settings.api_v1_prefix}/skill/job-frontier/refresh/{{run_id}}",
    },
)


@router.get("", summary="技能能力清单（访客可读）")
async def list_capabilities():
    return success(
        {
            "skill": "offerpilot",
            "version": settings.app_version,
            "capabilities": list(CAPABILITIES),
        }
    )


@router.post("/resumes", status_code=202, summary="生成简历（异步编译，等价 POST /resumes）")
async def create_resume(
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
        background_tasks.add_task(resume_service.run_task, task.id)
    data = resume_service.serialize_created(task, current_user)
    # 与既有接口共用同一服务，轮询地址改指技能入口，调用方只需记住一套前缀
    data["poll_url"] = f"{settings.api_v1_prefix}/skill/resumes/{task.id}"
    return success(data, message="accepted", status_code=202)


@router.get("/resumes/{task_id}", summary="查询简历任务")
async def get_resume(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"task": await resume_service.get_task(db, current_user.id, task_id)})


@router.get("/resumes/{task_id}/files/{file_type}", summary="下载简历产物（pdf / tex）")
async def download_resume(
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


@router.post("/reports", status_code=202, summary="生成诊断报告（等价 POST /reports）")
async def create_report(
    payload: ReportCreate,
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
    report, _created = await report_service.create_report(
        db, current_user, payload, idempotency_key
    )
    data = report_service.create_accepted_payload(report, current_user)
    data["poll_url"] = f"{settings.api_v1_prefix}/skill/reports/{report.id}"
    return success(data, message="accepted", status_code=202)


@router.get("/reports/{report_id}", summary="查询诊断报告")
async def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"report": await report_service.get_report(db, current_user.id, report_id)})


def _validate_frontier_request(payload: JobFrontierRefreshRequest) -> None:
    from scripts.job_market.sources import SOURCES

    if not payload.include_jobs and not payload.include_tech_frontier:
        raise ApiError(10001, "include_jobs 与 include_tech_frontier 至少开启一项")
    unknown = [item for item in payload.job_sources if item not in SOURCES]
    if unknown:
        raise ApiError(10001, f"未知岗位来源：{', '.join(unknown)}")


@router.post(
    "/job-frontier/refresh",
    status_code=202,
    summary="触发岗位 / 技术前沿抓取（管理员）",
)
async def refresh_job_frontier(
    payload: JobFrontierRefreshRequest,
    background_tasks: BackgroundTasks,
    _: User = Depends(require_admin),
):
    _validate_frontier_request(payload)
    run = skill_service.create_run(payload)
    background_tasks.add_task(skill_service.run_job_frontier, run["run_id"])
    data = skill_service.serialize_run(run)
    data["poll_url"] = f"{settings.api_v1_prefix}/skill/job-frontier/refresh/{run['run_id']}"
    return success(data, message="accepted", status_code=202)


@router.get("/job-frontier/refresh/{run_id}", summary="查询抓取运行状态（管理员）")
async def get_job_frontier_run(
    run_id: str,
    _: User = Depends(require_admin),
):
    return success({"run": skill_service.serialize_run(skill_service.get_run(run_id))})
