"""额度服务：MVP 只做简单计数。

约束（甲方口径）：
- 上财学生第一批用户享免费额度，演示账号不限；
- 不做积分流水 / 充值 / 套餐；
- 扣减必须是单条原子 UPDATE（`quota_remaining = quota_remaining - 1` 且带
  `quota_remaining > 0` 条件），禁止“读-改-写”；
- 幂等由调用方保证：同一 Idempotency-Key 命中已有任务时不扣减。
"""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import User, UserStatus


def is_unlimited(user: User) -> bool:
    if user.entitlement_type == "UNLIMITED":
        return True
    demo_phones = {
        item.strip() for item in settings.demo_unlimited_phones.split(",") if item.strip()
    }
    return user.phone in demo_phones


def quota_payload(user: User) -> dict:
    return {
        "entitlement_type": user.entitlement_type,
        "quota_remaining": user.quota_remaining,
        "unlimited": is_unlimited(user),
    }


async def consume_quota(db: AsyncSession, user: User) -> None:
    """原子扣减一次；不足时抛 429 / 50005。"""
    if is_unlimited(user):
        return
    result = await db.execute(
        update(User)
        .where(
            User.id == user.id,
            User.status == UserStatus.ACTIVE,
            User.entitlement_type != "UNLIMITED",
            User.quota_remaining.is_not(None),
            User.quota_remaining > 0,
        )
        .values(quota_remaining=User.quota_remaining - 1)
    )
    if not result.rowcount:
        await db.rollback()
        raise ApiError(50005)


async def get_quota(db: AsyncSession, user_id: str) -> dict:
    row = (
        await db.execute(
            select(User.entitlement_type, User.quota_remaining, User.phone).where(
                User.id == user_id
            )
        )
    ).first()
    if row is None:
        raise ApiError(30002)
    entitlement_type, remaining, phone = row
    demo_phones = {
        item.strip() for item in settings.demo_unlimited_phones.split(",") if item.strip()
    }
    return {
        "entitlement_type": entitlement_type,
        "quota_remaining": remaining,
        "unlimited": entitlement_type == "UNLIMITED" or phone in demo_phones,
    }
