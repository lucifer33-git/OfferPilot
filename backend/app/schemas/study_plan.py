"""学习规划请求模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.core.config import settings
from app.schemas.common import StrictModel

StudyTaskStatus = Literal["TODO", "DOING", "DONE"]
StudyFocus = Literal["SKILL_GAP", "PROJECT", "INTERVIEW", "APPLICATION"]


class StudyPlanCreate(StrictModel):
    target_job_id: str | None = Field(default=None, max_length=36)
    target_job_title: str | None = Field(default=None, min_length=1, max_length=64)
    horizon_weeks: int = Field(
        default=4, ge=1, le=settings.study_plan_max_weeks, description="规划周期（周）"
    )
    focus: list[StudyFocus] = Field(default_factory=list, max_length=4)


class StudyPlanTaskUpdate(StrictModel):
    status: StudyTaskStatus
