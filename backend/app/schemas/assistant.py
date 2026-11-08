"""站内 AI 助手请求模型。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import StrictModel


class AssistantMessageCreate(StrictModel):
    session_id: str | None = Field(
        default=None,
        max_length=36,
        description="会话 ID；首次对话传 null，由后端新建会话",
    )
    message: str = Field(
        min_length=1,
        max_length=5000,
        description="用户消息（去首尾空白后不超过 2000 字符，超出返回 100007）",
    )
