"""一对一私信服务（MVP 轮询）。

安全与归属：
- 所有读写都先校验会话属于当前用户（user_low_id / user_high_id 之一），
  不属于自己统一 404，不区分「无权」与「不存在」；
- 不返回对方手机号；消息正文不写日志。
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import (
    Conversation,
    ConversationReadState,
    Message,
    User,
    UserStatus,
)
from app.utils.context import iso_now, utcnow


def _pair(user_id: str, peer_id: str) -> tuple[str, str]:
    return (user_id, peer_id) if user_id < peer_id else (peer_id, user_id)


async def _peer(db: AsyncSession, conversation: Conversation, user_id: str) -> User | None:
    peer_id = (
        conversation.user_high_id
        if conversation.user_low_id == user_id
        else conversation.user_low_id
    )
    return await db.scalar(select(User).where(User.id == peer_id))


def _peer_dict(user: User | None) -> dict | None:
    if user is None:
        return None
    return {"id": user.id, "nickname": user.nickname, "avatar_url": user.avatar_url}


async def _last_read_at(
    db: AsyncSession, conversation_id: str, user_id: str
) -> object | None:
    return await db.scalar(
        select(ConversationReadState.last_read_at).where(
            ConversationReadState.conversation_id == conversation_id,
            ConversationReadState.user_id == user_id,
        )
    )


async def _unread_count(
    db: AsyncSession, conversation_id: str, user_id: str
) -> int:
    last_read = await _last_read_at(db, conversation_id, user_id)
    conditions = [
        Message.conversation_id == conversation_id,
        Message.sender_id != user_id,
    ]
    if last_read is not None:
        conditions.append(Message.created_at > last_read)
    return (await db.scalar(select(func.count()).select_from(Message).where(*conditions))) or 0


async def _conversation_dict(
    db: AsyncSession, conversation: Conversation, user_id: str
) -> dict:
    peer = await _peer(db, conversation, user_id)
    return {
        "id": conversation.id,
        "peer": _peer_dict(peer),
        "last_message_preview": conversation.last_message_preview,
        "last_message_at": (
            iso_now(conversation.last_message_at) if conversation.last_message_at else None
        ),
        "unread_count": await _unread_count(db, conversation.id, user_id),
        "created_at": iso_now(conversation.created_at),
        "updated_at": iso_now(conversation.updated_at),
    }


async def get_or_create_conversation(
    db: AsyncSession, user: User, peer_user_id: str
) -> dict:
    if peer_user_id == user.id:
        raise ApiError(10001, "不能与自己发起会话")
    peer = await db.scalar(
        select(User).where(User.id == peer_user_id, User.status == UserStatus.ACTIVE)
    )
    if peer is None:
        raise ApiError(30002, "对方用户不存在")

    low_id, high_id = _pair(user.id, peer.id)
    conversation = await db.scalar(
        select(Conversation).where(
            Conversation.user_low_id == low_id,
            Conversation.user_high_id == high_id,
        )
    )
    if conversation is not None:
        return {"conversation": await _conversation_dict(db, conversation, user.id)}

    conversation = Conversation(user_low_id=low_id, user_high_id=high_id)
    db.add(conversation)
    try:
        await db.commit()
    except IntegrityError:
        # 并发创建：唯一键兜底，回滚后读取已存在会话
        await db.rollback()
        conversation = await db.scalar(
            select(Conversation).where(
                Conversation.user_low_id == low_id,
                Conversation.user_high_id == high_id,
            )
        )
        if conversation is None:
            raise
    await db.refresh(conversation)
    return {"conversation": await _conversation_dict(db, conversation, user.id)}


async def list_conversations(
    db: AsyncSession, user_id: str, *, page: int, page_size: int
) -> dict:
    membership = or_(
        Conversation.user_low_id == user_id, Conversation.user_high_id == user_id
    )
    total = (
        await db.scalar(select(func.count()).select_from(Conversation).where(membership))
    ) or 0
    conversations = (
        await db.scalars(
            select(Conversation)
            .where(membership)
            .order_by(
                func.coalesce(Conversation.last_message_at, Conversation.created_at).desc(),
                Conversation.id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    items = [await _conversation_dict(db, item, user_id) for item in conversations]
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def _get_conversation(
    db: AsyncSession, user_id: str, conversation_id: str
) -> Conversation:
    conversation = await db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            or_(
                Conversation.user_low_id == user_id,
                Conversation.user_high_id == user_id,
            ),
        )
    )
    if conversation is None:
        raise ApiError(10002, "会话不存在")
    return conversation


def _message_dict(message: Message, user_id: str) -> dict:
    return {
        "id": message.id,
        "conversation_id": message.conversation_id,
        "sender_id": message.sender_id,
        "is_mine": message.sender_id == user_id,
        "body": message.body,
        "created_at": iso_now(message.created_at),
    }


async def list_messages(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
    *,
    page: int,
    page_size: int,
) -> dict:
    await _get_conversation(db, user_id, conversation_id)
    total = (
        await db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.conversation_id == conversation_id)
        )
    ) or 0
    messages = (
        await db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return {
        "items": [_message_dict(item, user_id) for item in messages],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def send_message(
    db: AsyncSession, user: User, conversation_id: str, body: str
) -> dict:
    conversation = await _get_conversation(db, user.id, conversation_id)
    text = body.strip()
    if not text:
        raise ApiError(10001, "消息内容不能为空")
    if len(text) > settings.messaging_max_body_length:
        raise ApiError(10001, "消息内容过长")

    now = utcnow()
    message = Message(
        conversation_id=conversation.id,
        sender_id=user.id,
        body=text,
        created_at=now,
    )
    conversation.last_message_at = now
    conversation.last_message_preview = text[: settings.messaging_preview_length]
    db.add(message)

    state = await db.scalar(
        select(ConversationReadState).where(
            ConversationReadState.conversation_id == conversation.id,
            ConversationReadState.user_id == user.id,
        )
    )
    if state is None:
        db.add(
            ConversationReadState(
                conversation_id=conversation.id, user_id=user.id, last_read_at=now
            )
        )
    else:
        state.last_read_at = now

    await db.commit()
    await db.refresh(message)
    return _message_dict(message, user.id)


async def mark_read(
    db: AsyncSession, user_id: str, conversation_id: str
) -> dict:
    conversation = await _get_conversation(db, user_id, conversation_id)
    now = utcnow()
    state = await db.scalar(
        select(ConversationReadState).where(
            ConversationReadState.conversation_id == conversation.id,
            ConversationReadState.user_id == user_id,
        )
    )
    if state is None:
        db.add(
            ConversationReadState(
                conversation_id=conversation.id, user_id=user_id, last_read_at=now
            )
        )
    else:
        state.last_read_at = now
    await db.commit()
    return {
        "conversation_id": conversation.id,
        "last_read_at": iso_now(now),
        "unread_count": 0,
    }


__all__ = [
    "get_or_create_conversation",
    "list_conversations",
    "list_messages",
    "mark_read",
    "send_message",
]
