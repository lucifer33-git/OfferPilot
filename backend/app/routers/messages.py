"""一对一私信接口（MVP 轮询，不做 WebSocket）。

鉴权：全部需要登录；会话 / 消息按成员关系校验归属，非本人会话统一 404。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.pagination import PageParams
from app.models import User
from app.schemas.message import ConversationCreate, MessageCreate
from app.services import message as message_service

router = APIRouter(prefix="/conversations", tags=["私信"])


@router.get("", summary="我的会话列表")
async def list_conversations(
    page: PageParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await message_service.list_conversations(
            db, current_user.id, page=page.page, page_size=page.page_size
        )
    )


@router.post("", summary="创建或打开与某人的会话")
async def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await message_service.get_or_create_conversation(
            db, current_user, payload.peer_user_id
        )
    )


@router.get("/{conversation_id}/messages", summary="消息列表（按时间倒序分页）")
async def list_messages(
    conversation_id: str,
    page: PageParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await message_service.list_messages(
            db,
            current_user.id,
            conversation_id,
            page=page.page,
            page_size=page.page_size,
        )
    )


@router.post("/{conversation_id}/messages", status_code=201, summary="发送消息")
async def send_message(
    conversation_id: str,
    payload: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    message = await message_service.send_message(
        db, current_user, conversation_id, payload.body
    )
    return success({"message": message}, message="created", status_code=201)


@router.post("/{conversation_id}/read", summary="标记会话已读")
async def mark_read(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(await message_service.mark_read(db, current_user.id, conversation_id))
