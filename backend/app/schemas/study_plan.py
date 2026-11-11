"""学习规划请求模型。

v2 起计划按知识点组织，不再接收“规划周期（周）”字段。
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.schemas.common import StrictModel

StudyTaskStatus = Literal["TODO", "DOING", "DONE"]
StudyFocus = Literal["SKILL_GAP", "PROJECT", "INTERVIEW", "APPLICATION"]


class StudyPlanCreate(StrictModel):
    target_job_id: str | None = Field(default=None, max_length=36)
    target_job_title: str | None = Field(default=None, min_length=1, max_length=64)
    focus: list[StudyFocus] = Field(default_factory=list, max_length=4)


class StudyPlanTaskUpdate(StrictModel):
    status: StudyTaskStatus
