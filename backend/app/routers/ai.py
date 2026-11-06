"""用户自带模型配置（BYOK）接口。

鉴权：全部需要登录；配置按 user_id 隔离，A 的配置不会被 B 读取或复用。
返回体永远不包含明文密钥，只返回后四位 `key_hint`。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.ai import AIConfigTest, AIConfigUpsert
from app.services import ai_config as ai_service

router = APIRouter(prefix="/ai", tags=["AI 模型配置（BYOK）"])


@router.get("/config", summary="读取当前用户的 AI 配置（不含明文密钥）")
async def get_ai_config(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(await ai_service.get_config(db, current_user.id))


@router.put("/config", summary="保存/更新 AI 配置（保存前做连通性测试）")
async def put_ai_config(
    payload: AIConfigUpsert,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(await ai_service.upsert_config(db, current_user.id, payload))


@router.post("/test", summary="连通性测试（前端契约路径，不落库）")
async def test_ai_connection(
    payload: AIConfigTest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(await ai_service.test_config(db, current_user.id, payload))


@router.post("/config/test", summary="连通性测试（不落库，支持一次性密钥）")
async def test_ai_config(
    payload: AIConfigTest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(await ai_service.test_config(db, current_user.id, payload))


@router.delete("/config", summary="清除 AI 配置")
async def delete_ai_config(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await ai_service.delete_config(db, current_user.id)
    return success({"deleted": True})
