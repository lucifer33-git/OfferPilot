"""简历任务请求模型。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import StrictModel


class ResumeCreate(StrictModel):
    title: str = Field(default="我的简历", min_length=1, max_length=50)
    target_job_id: str | None = Field(default=None, max_length=36)
    # 模板 id 必须存在于 GET /resume-templates；默认经典单栏
    template_id: str = Field(default="classic", min_length=2, max_length=32)
