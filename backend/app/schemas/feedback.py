"""用户反馈请求模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.schemas.common import StrictModel

FeedbackType = Literal[
    "FEATURE_SUGGESTION",
    "PROBLEM_REPORT",
    "CONTENT_CORRECTION",
    "OTHER",
]
FeedbackStatus = Literal["NEW", "PROCESSING", "RESOLVED", "CLOSED"]


class FeedbackCreate(StrictModel):
    """提交反馈：内容长度上限由服务层按配置校验。"""

    type: FeedbackType
    content: str = Field(min_length=1, max_length=4000)
    contact: str | None = Field(default=None, max_length=120)
    page_path: str | None = Field(default=None, max_length=256)


class FeedbackStatusUpdate(StrictModel):
    status: FeedbackStatus
