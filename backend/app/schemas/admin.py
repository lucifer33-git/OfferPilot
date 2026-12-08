"""管理端请求模型：管理员角色授予/变更。"""

from __future__ import annotations

from typing import Literal

from app.schemas.common import StrictModel

AssignableRole = Literal["SCHOOL_ADMIN", "SUPER_ADMIN"]


class AdminRoleUpdate(StrictModel):
    """授予 / 变更管理员：目标角色。"""

    role: AssignableRole
