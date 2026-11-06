"""报告相关请求模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import StrictModel

Focus = Literal["SKILL_GAP", "SALARY", "INTERVIEW", "LEARNING", "CITY"]


class ReportCreate(StrictModel):
    target_job_id: str | None = Field(default=None, max_length=36)
    target_job_title: str | None = Field(default=None, min_length=1, max_length=32)
    focus: list[Focus] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def _target_required(self):
        # 未定规则：目标岗位二选一，先用显式校验承接（TODO：产品确认是否允许泛化报告）
        if not self.target_job_id and not self.target_job_title:
            raise ValueError("target_job_id 与 target_job_title 至少填写一项")
        return self
