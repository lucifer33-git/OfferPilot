"""管理员角色：启动绑定与注册时绑定（均由配置驱动，不写死账号）。"""

from __future__ import annotations

import logging

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import User, UserRole

logger = logging.getLogger("app.admin")


def apply_bootstrap_admin(user: User) -> bool:
    """注册/登录后调用：学号命中配置则提升为 ADMIN；未命中不做任何事。"""
    student_ids = settings.admin_bootstrap_student_id_set
    if not student_ids or not user.student_id:
        return False
    if user.student_id not in student_ids:
        return False
    if user.role == UserRole.ADMIN:
        return False
    user.role = UserRole.ADMIN
    return True


async def ensure_admin_bootstrap(db: AsyncSession) -> int:
    """启动时对已注册账号生效；账号尚未注册只记日志，不阻断启动。"""
    student_ids = sorted(settings.admin_bootstrap_student_id_set)
    if not student_ids:
        return 0
    result = await db.execute(
        update(User)
        .where(User.student_id.in_(student_ids), User.role != UserRole.ADMIN)
        .values(role=UserRole.ADMIN)
    )
    promoted = result.rowcount or 0
    await db.commit()
    if promoted:
        logger.info("已按配置提升 %s 个账号为管理员", promoted)
    else:
        logger.info(
            "ADMIN_BOOTSTRAP_STUDENT_IDS 已配置，但匹配账号尚未注册；"
            "注册后会自动提升，或运行 scripts/grant_admin.py"
        )
    return promoted


def bootstrap_ids() -> frozenset[str]:
    return settings.admin_bootstrap_student_id_set


__all__ = ["apply_bootstrap_admin", "bootstrap_ids", "ensure_admin_bootstrap"]
