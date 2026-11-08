"""管理端请求模型：管理员角色授予/变更。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.schemas.common import StrictModel

AssignableRole = Literal["SCHOOL_ADMIN", "SUPER_ADMIN"]


class AdminRoleUpdate(StrictModel):
    """授予 / 变更管理员：目标角色 + 学校（SCHOOL_ADMIN 必填）。"""

    role: AssignableRole
    school_code: str | None = Field(default=None, max_length=32)
