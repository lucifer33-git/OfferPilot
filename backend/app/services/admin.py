"""管理员角色：配置引导、管理员增删改与审计。

口径：
- 角色三档 `USER / SCHOOL_ADMIN / SUPER_ADMIN`，不再有 `ADMIN`；
- 引导配置支持 `学号[:角色[:学校]]`，只写学号时按 `SUPER_ADMIN` 处理（历史兼容）；
- 管理员管理接口仅 SUPER_ADMIN 可用，且禁止降级/撤销最后一个 SUPER_ADMIN；
- 每次实际变更都写一条审计（操作人、目标、前后角色、学校、来源 IP、时间）。
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import AdminRoleAudit, User, UserRole

logger = logging.getLogger("app.admin")

_ROLE_RANK = {
    UserRole.USER: 0,
    # 历史残留值：仅用于引导提升时不被挡住，不参与权限判断
    "ADMIN": 1,
    UserRole.SCHOOL_ADMIN: 1,
    UserRole.SUPER_ADMIN: 2,
}
_ASSIGNABLE_ROLES = (UserRole.SCHOOL_ADMIN, UserRole.SUPER_ADMIN)


def _bootstrap_entry(user: User) -> tuple[str, str | None] | None:
    entries = settings.admin_bootstrap_entries
    if not entries or not user.student_id:
        return None
    return entries.get(user.student_id)


def apply_bootstrap_admin(user: User) -> bool:
    """注册/登录后调用：学号命中配置则按配置角色提升并绑定学校。"""
    entry = _bootstrap_entry(user)
    if entry is None:
        return False
    role, school = entry
    current_rank = _ROLE_RANK.get(user.role, 0)
    target_rank = _ROLE_RANK.get(role, 0)
    changed = False
    if target_rank > current_rank:
        user.role = role
        changed = True
    if school and user.school_code != school:
        user.school_code = school
        changed = True
    return changed


async def ensure_admin_bootstrap(db: AsyncSession) -> int:
    """启动时对已注册账号生效；账号尚未注册只记日志，不阻断启动。"""
    entries = settings.admin_bootstrap_entries
    if not entries:
        return 0
    promoted = 0
    for student_id, (role, school) in sorted(entries.items()):
        values: dict[str, Any] = {"role": role}
        if school:
            values["school_code"] = school
        result = await db.execute(
            update(User).where(User.student_id == student_id).values(**values)
        )
        promoted += result.rowcount or 0
    await db.commit()
    if promoted:
        logger.info("已按配置更新 %s 个账号的管理员角色/学校", promoted)
    else:
        logger.info(
            "ADMIN_BOOTSTRAP_STUDENT_IDS 已配置，但匹配账号尚未注册或角色未变化；"
            "注册后会自动生效"
        )
    return promoted


def bootstrap_ids() -> frozenset[str]:
    return settings.admin_bootstrap_student_id_set


def admin_payload(user: User) -> dict[str, Any]:
    """管理端用户摘要：学号脱敏，不返回密码哈希等敏感字段。"""
    from app.utils.context import iso_now
    from app.utils.masking import mask_student_id

    return {
        "id": user.id,
        "student_id": mask_student_id(user.student_id),
        "nickname": user.nickname,
        "role": user.role,
        "school_code": user.school_code,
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


async def _target_user(db: AsyncSession, student_id: str) -> User:
    cleaned = (student_id or "").strip()
    if not cleaned:
        raise ApiError(10001, "学号不能为空")
    user = await db.scalar(select(User).where(User.student_id == cleaned))
    if user is None:
        raise ApiError(30002, "该学号尚未注册，请确认学号后重试")
    return user


def _validated_school(role: str, school_code: str | None) -> str | None:
    school = (school_code or "").strip().upper() or None
    if school and school not in settings.school_code_set:
        raise ApiError(
            10001, f"学校代码非法，仅允许：{', '.join(settings.school_code_list)}"
        )
    if role == UserRole.SCHOOL_ADMIN and not school:
        raise ApiError(10001, "授予 SCHOOL_ADMIN 必须指定学校")
    return school


def _audit(
    db: AsyncSession,
    *,
    actor: User,
    target: User,
    action: str,
    old_role: str | None,
    new_role: str | None,
    school_code: str | None,
    source_ip: str | None,
) -> None:
    db.add(
        AdminRoleAudit(
            actor_id=actor.id,
            target_user_id=target.id,
            action=action,
            old_role=old_role,
            new_role=new_role,
            school_code=school_code,
            source_ip=source_ip,
        )
    )


async def list_admins(
    db: AsyncSession,
    *,
    school_code: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    conditions = [User.role.in_(UserRole.ADMIN_ROLES)]
    school = (school_code or "").strip().upper()
    if school:
        conditions.append(User.school_code == school)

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
    student_id: str,
    role: str,
    school_code: str | None,
    source_ip: str | None,
) -> dict[str, Any]:
    if role not in _ASSIGNABLE_ROLES:
        raise ApiError(
            10001,
            f"目标角色非法，仅允许：{', '.join(_ASSIGNABLE_ROLES)}",
        )
    target = await _target_user(db, student_id)

    old_role = target.role
    old_school = target.school_code
    school = _validated_school(role, school_code) or old_school
    if old_role == role and school == old_school:
        return admin_payload(target)

    await _guard_last_super_admin(db, target)

    target.role = role
    target.school_code = school
    action = "CHANGE" if old_role in UserRole.ADMIN_ROLES else "GRANT"
    _audit(
        db,
        actor=actor,
        target=target,
        action=action,
        old_role=old_role,
        new_role=role,
        school_code=school,
        source_ip=source_ip,
    )
    await db.commit()
    await db.refresh(target)
    return admin_payload(target)


async def revoke_admin(
    db: AsyncSession,
    *,
    actor: User,
    student_id: str,
    source_ip: str | None,
) -> dict[str, Any]:
    target = await _target_user(db, student_id)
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
        school_code=target.school_code,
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
