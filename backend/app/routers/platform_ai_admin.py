"""平台级 AI 算力配置接口：仅 SUPER_ADMIN 可调用。

- 读取 / 局部更新平台 key、模型与开关；
- 连通性测试只返回耗时、上游状态与是否成功，不回显密钥与上游原文；
- 用量接口返回全局累计、当日用量与按用户聚合的 Top N；
- 密钥只回显后四位，任何响应都不包含明文或密文。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import require_super_admin
from app.models import User
from app.schemas.platform_ai import PlatformAIConfigUpdate
from app.services import platform_ai as platform_ai_service
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/admin/ai", tags=["管理端"])


def _client_ip(request: Request) -> str:
    client = request.client
    return resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )


@router.get("/platform", summary="读取平台 AI 配置（仅超级管理员）")
async def read_platform_config(
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(await platform_ai_service.get_config(db))


@router.put("/platform", summary="更新平台 AI 配置（仅超级管理员）")
async def update_platform_config(
    payload: PlatformAIConfigUpdate,
    request: Request,
    actor: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await platform_ai_service.upsert_config(
            db, actor=actor, payload=payload, source_ip=_client_ip(request)
        )
    )


@router.post("/platform/test", summary="平台 AI 连通性测试（仅超级管理员）")
async def test_platform_config(
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(await platform_ai_service.probe(db))


@router.get("/platform/usage", summary="平台 AI 用量统计（仅超级管理员）")
async def read_platform_usage(
    top: int = Query(10, ge=1, le=50, description="按当日调用次数取前 N 个用户"),
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(await platform_ai_service.usage_summary(db, top_n=top))
