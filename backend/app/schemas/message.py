"""私信请求模型（MVP 轮询）。"""

from __future__ import annotations

from pydantic import Field

from app.core.config import settings
from app.schemas.common import StrictModel


class ConversationCreate(StrictModel):
    peer_user_id: str = Field(min_length=1, max_length=36, description="对方用户 ID")


class MessageCreate(StrictModel):
    body: str = Field(
        min_length=1,
        max_length=settings.messaging_max_body_length,
        description="消息正文，纯文本",
    )
