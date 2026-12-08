"""管理员角色：配置引导、管理员增删改与审计。

口径：
- 角色三档 `USER / SCHOOL_ADMIN / SUPER_ADMIN`（`SCHOOL_ADMIN` 保留为通用管理员角色名）；
- 引导配置支持 `手机号[:角色]`，只写手机号时按 `SUPER_ADMIN` 处理；
- 管理员管理接口仅 SUPER_ADMIN 可用，且禁止降级/撤销最后一个 SUPER_ADMIN；
- 每次实际变更都写一条审计（操作人、目标、前后角色、来源 IP、时间）。
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import AdminRoleAudit, User, UserRole
from app.utils.masking import mask_phone

logger = logging.getLogger("app.admin")

_ROLE_RANK = {
    UserRole.USER: 0,
    "ADMIN": 1,
    UserRole.SCHOOL_ADMIN: 1,
    UserRole.SUPER_ADMIN: 2,
}
_ASSIGNABLE_ROLES = (UserRole.SCHOOL_ADMIN, UserRole.SUPER_ADMIN)


def _bootstrap_entry(user: User) -> str | None:
    entries = settings.admin_bootstrap_entries
    if not entries or not user.phone:
        return None
    return entries.get(user.phone)


def apply_bootstrap_admin(user: User) -> bool:
    """注册/登录后调用：手机号命中配置则按配置角色提升。"""
    role = _bootstrap_entry(user)
    if role is None:
        return False
    if _ROLE_RANK.get(role, 0) > _ROLE_RANK.get(user.role, 0):
        user.role = role
        return True
    return False


async def ensure_admin_bootstrap(db: AsyncSession) -> int:
    """启动时对已注册账号生效；账号尚未注册只记日志，不阻断启动。"""
    entries = settings.admin_bootstrap_entries
    if not entries:
        return 0
    promoted = 0
    for phone, role in sorted(entries.items()):
        result = await db.execute(
            update(User).where(User.phone == phone).values(role=role)
        )
        promoted += result.rowcount or 0
    await db.commit()
    if promoted:
        logger.info("已按配置更新 %s 个账号的管理员角色", promoted)
    else:
        logger.info(
            "ADMIN_BOOTSTRAP_PHONES 已配置，但匹配账号尚未注册；注册后会自动生效"
        )
    return promoted


def bootstrap_ids() -> frozenset[str]:
    return settings.admin_bootstrap_phone_set


def admin_payload(user: User) -> dict[str, Any]:
    """管理端用户摘要：手机号脱敏，不返回密码哈希等敏感字段。"""
    from app.utils.context import iso_now

    return {
        "id": user.id,
        "phone": mask_phone(user.phone),
        "nickname": user.nickname,
        "role": user.role,
        "status": user.status,
        "created_at": iso_now(user.created_at),
    }


async def _super_admin_count(db: AsyncSession) -> int:
    return int(
        (
            await db.scalar(
                select(func.count())
                .select_from(User)
                .where(User.role == UserRole.SUPER_ADMIN)
            )
        )
        or 0
    )


async def _guard_last_super_admin(db: AsyncSession, target: User) -> None:
    """目标当前是 SUPER_ADMIN 且系统中仅剩他一个时，禁止降级/撤销。"""
    if target.role != UserRole.SUPER_ADMIN:
        return
    if await _super_admin_count(db) <= 1:
        raise ApiError(
            90003, "不能降级或撤销最后一个超级管理员；请先授予其他账号 SUPER_ADMIN"
        )


async def _target_user(db: AsyncSession, phone: str) -> User:
    cleaned = (phone or "").strip()
    if not cleaned:
        raise ApiError(10001, "手机号不能为空")
    user = await db.scalar(select(User).where(User.phone == cleaned))
    if user is None:
        raise ApiError(30002, "该手机号尚未注册，请确认后重试")
    return user


def _audit(
    db: AsyncSession,
    *,
    actor: User,
    target: User,
    action: str,
    old_role: str | None,
    new_role: str | None,
    source_ip: str | None,
) -> None:
    db.add(
        AdminRoleAudit(
            actor_id=actor.id,
            target_user_id=target.id,
            action=action,
            old_role=old_role,
            new_role=new_role,
            source_ip=source_ip,
        )
    )


async def list_admins(
    db: AsyncSession,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    conditions = [User.role.in_(UserRole.ADMIN_ROLES)]

    total = int(
        (
            await db.scalar(
                select(func.count()).select_from(User).where(*conditions)
            )
        )
        or 0
    )
    rows = list(
        (
            await db.scalars(
                select(User)
                .where(*conditions)
                .order_by(User.role, User.created_at)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    return {
        "items": [admin_payload(row) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def set_admin_role(
    db: AsyncSession,
    *,
    actor: User,
    phone: str,
    role: str,
    source_ip: str | None,
) -> dict[str, Any]:
    if role not in _ASSIGNABLE_ROLES:
        raise ApiError(
            10001,
            f"目标角色非法，仅允许：{', '.join(_ASSIGNABLE_ROLES)}",
        )
    target = await _target_user(db, phone)

    old_role = target.role
    if old_role == role:
        return admin_payload(target)

    await _guard_last_super_admin(db, target)

    target.role = role
    action = "CHANGE" if old_role in UserRole.ADMIN_ROLES else "GRANT"
    _audit(
        db,
        actor=actor,
        target=target,
        action=action,
        old_role=old_role,
        new_role=role,
        source_ip=source_ip,
    )
    await db.commit()
    await db.refresh(target)
    return admin_payload(target)


async def revoke_admin(
    db: AsyncSession,
    *,
    actor: User,
    phone: str,
    source_ip: str | None,
) -> dict[str, Any]:
    target = await _target_user(db, phone)
    if target.role == UserRole.USER:
        return admin_payload(target)

    await _guard_last_super_admin(db, target)

    old_role = target.role
    target.role = UserRole.USER
    _audit(
        db,
        actor=actor,
        target=target,
        action="REVOKE",
        old_role=old_role,
        new_role=UserRole.USER,
        source_ip=source_ip,
    )
    await db.commit()
    await db.refresh(target)
    return admin_payload(target)


__all__ = [
    "admin_payload",
    "apply_bootstrap_admin",
    "bootstrap_ids",
    "ensure_admin_bootstrap",
    "list_admins",
    "revoke_admin",
    "set_admin_role",
]
