"""求职报告接口。

鉴权：全部需要登录；列表 / 详情仅返回本人数据，他人报告统一 404。
创建需要 `Idempotency-Key`（8–64 字符），同键同请求返回原报告。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Header, Response
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.pagination import PageParams
from app.models import User
from app.schemas.report import ReportCreate
from app.services import report as report_service
from app.services import report_pdf

ReportStatus = Literal["PENDING", "RUNNING", "SUCCEEDED", "FAILED", "CANCELED"]

router = APIRouter(prefix="/reports", tags=["求职报告"])


@router.post("", status_code=202, summary="创建求职报告任务（同步骨架）")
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
    return success(
        report_service.create_accepted_payload(report, current_user),
        message="accepted",
        status_code=202,
    )


@router.get("", summary="我的报告列表")
async def list_reports(
    page: PageParams = Depends(),
    status: ReportStatus | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await report_service.list_reports(
        db,
        current_user.id,
        status=status,
        page=page.page,
        page_size=page.page_size,
    )
    return success(data)


@router.get("/{report_id}", summary="报告详情（轮询）")
async def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success({"report": await report_service.get_report(db, current_user.id, report_id)})


@router.get("/{report_id}/files/pdf", summary="下载求职报告 PDF")
async def download_report_pdf(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    path = await report_pdf.ensure_report_pdf(db, current_user.id, report_id)
    return FileResponse(
        path=Path(path),
        media_type="application/pdf",
        filename=report_pdf.PDF_FILENAME,
        headers={"Cache-Control": "private, no-store"},
    )


@router.delete("/{report_id}", status_code=204, summary="删除报告")
async def delete_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await report_service.delete_report(db, current_user.id, report_id)
    return Response(status_code=204)
