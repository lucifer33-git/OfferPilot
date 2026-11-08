"""额度服务：MVP 只做简单计数 + 新用户简历免费窗口。

约束（甲方口径）：
- 上财学生第一批用户享免费额度，演示账号不限；
- 不做积分流水 / 充值 / 套餐；
- 扣减必须是单条原子 UPDATE（`quota_remaining = quota_remaining - 1` 且带
  `quota_remaining > 0` 条件），禁止“读-改-写”；
- 幂等由调用方保证：同一 Idempotency-Key 命中已有任务时不扣减。

免费窗口（2026-11 新增）：
- 注册后 `RESUME_FREE_WINDOW_DAYS`（默认 14）天内简历生成免费、不扣额度；
- 口径为 `now < users.created_at + N 天`，按注册时刻起算，含第 N 天；
  不设「每天 1 次」等每日限制，窗口内可多次免费生成；
- 窗口结束后自动回到原有额度扣减逻辑，无需额外定时任务；
- 免费窗口**只作用于简历生成**，求职报告等其他消耗额度的场景仍正常扣减。

额度展示口径（前端必须按 `resume_quota_mode` 渲染，避免误导）：
- `UNLIMITED`：不限次数（演示账号 / entitlement_type=UNLIMITED）；
- `FREE_WINDOW`：新人简历免费期内不限次数，**不要显示「已消耗 N 次」**；
  `quota_remaining` 仍是共享额度池的真实余额，免费期内保持不变，不能据此反推消耗；
- `QUOTA`：按次数展示 `quota_remaining`。
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import User, UserStatus
from app.utils.context import iso_now, utcnow

QUOTA_MODE_UNLIMITED = "UNLIMITED"
QUOTA_MODE_FREE_WINDOW = "FREE_WINDOW"
QUOTA_MODE_QUOTA = "QUOTA"


def is_unlimited(user: User) -> bool:
    if user.entitlement_type == "UNLIMITED":
        return True
    demo_phones = {
        item.strip() for item in settings.demo_unlimited_phones.split(",") if item.strip()
    }
    return user.phone in demo_phones


def resume_free_ends_at(user: User) -> datetime | None:
    """免费窗口结束时间（UTC naive）；窗口关闭或缺少注册时间时返回 None。"""
    window_days = settings.resume_free_window_days
    if window_days <= 0 or user.created_at is None:
        return None
    return user.created_at + timedelta(days=window_days)


def is_resume_free_active(user: User, *, now: datetime | None = None) -> bool:
    """当前是否处于新人简历免费窗口内（含第 N 天，精确到秒）。"""
    ends_at = resume_free_ends_at(user)
    if ends_at is None:
        return False
    return (now or utcnow()) < ends_at


def quota_mode(user: User, *, now: datetime | None = None) -> str:
    """简历生成额度展示模式：UNLIMITED 优先，其次新人免费窗口，最后才是次数。"""
    if is_unlimited(user):
        return QUOTA_MODE_UNLIMITED
    if is_resume_free_active(user, now=now):
        return QUOTA_MODE_FREE_WINDOW
    return QUOTA_MODE_QUOTA


def resume_free_payload(user: User, *, now: datetime | None = None) -> dict:
    """免费窗口的对外字段；窗口未生效时 active=false、ends_at=null。"""
    active = is_resume_free_active(user, now=now)
    ends_at = resume_free_ends_at(user) if active else None
    return {
        "active": active,
        "ends_at": iso_now(ends_at) if ends_at else None,
        "window_days": settings.resume_free_window_days,
    }


def quota_payload(user: User) -> dict:
    return {
        "entitlement_type": user.entitlement_type,
        "quota_remaining": user.quota_remaining,
        "unlimited": is_unlimited(user),
        # 仅描述「简历生成」的展示口径；报告等其他场景仍按 quota_remaining 扣减
        "resume_quota_mode": quota_mode(user),
        "resume_free": resume_free_payload(user),
    }


async def consume_quota(
    db: AsyncSession,
    user: User,
    *,
    insufficient_message: str | None = None,
    apply_resume_free_window: bool = False,
) -> None:
    """原子扣减一次；不足时抛 429 / 50005。

    - 不限额度账号直接跳过；
    - `apply_resume_free_window=True` 且处于新人免费窗口内时跳过，不改 `quota_remaining`；
    - 其余情况必须用单条带条件的 UPDATE 扣减，禁止读-改-写。
    """
    if is_unlimited(user):
        return
    if apply_resume_free_window and is_resume_free_active(user):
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
        raise ApiError(50005, insufficient_message)


async def get_quota(db: AsyncSession, user_id: str) -> dict:
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise ApiError(30002)
    return quota_payload(user)
