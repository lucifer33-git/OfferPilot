"""站内 AI 助手对话接口。

鉴权：全部需要登录；会话归属按 `user_id` 校验，越权/不存在统一 404 / 100008。
本接口只做鉴权与参数校验，业务在 `app/services/assistant.py`。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.assistant import AssistantMessageCreate
from app.services import assistant as assistant_service

router = APIRouter(prefix="/assistant", tags=["站内 AI 助手"])


@router.post("/messages", summary="发送消息并获取助手回复")
async def send_message(
    payload: AssistantMessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await assistant_service.send_message(db, current_user.id, payload)
    )


@router.get(
    "/sessions/{session_id}/messages",
    summary="读取会话历史（按时间升序）",
)
async def list_messages(
    session_id: str,
    limit: int = Query(default=20, ge=1, le=50, description="最多返回条数"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await assistant_service.list_messages(db, current_user.id, session_id, limit)
    )
