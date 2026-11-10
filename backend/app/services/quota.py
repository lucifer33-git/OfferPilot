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

from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import QuotaCheckIn, User, UserStatus
from app.utils.context import iso_now, utcnow

QUOTA_MODE_UNLIMITED = "UNLIMITED"
QUOTA_MODE_FREE_WINDOW = "FREE_WINDOW"
QUOTA_MODE_QUOTA = "QUOTA"

# 签到规则（产品已拍板）：每天 1 次、每次 3 次、总额度封顶 20 次
# 上海无夏令时，使用固定 UTC+8 偏移，避免 Windows 缺少 tzdata 时 ZoneInfo 加载失败
SHANGHAI_TZ = timezone(timedelta(hours=8))
CHECK_IN_DAILY_GRANT = 3
RESUME_QUOTA_CAP = 20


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
    payload = quota_payload(user)
    payload["checked_in_today"] = await has_checked_in_today(db, user_id)
    return payload


# ---------------------------------------------------------------- 每日签到


def shanghai_today(now: datetime | None = None) -> date:
    """按 Asia/Shanghai 自然日取日期；`now` 为 None 时使用当前 UTC 时刻。"""
    if now is None:
        moment = datetime.now(UTC)
    elif now.tzinfo is None:
        moment = now.replace(tzinfo=UTC)
    else:
        moment = now
    return moment.astimezone(SHANGHAI_TZ).date()


def _check_in_payload(
    record: QuotaCheckIn,
    *,
    already_checked_in: bool,
    quota_remaining: int | None,
    granted: int,
) -> dict:
    """签到结果：首次签到与同日重复签到共用同一结构。

    `granted` 表示**本次请求**实际发放的额度：同日重复签到固定为 0，
    不沿用首次签到记录的 `quota_granted`。
    """
    return {
        "check_in_id": record.id,
        "check_in_date": record.check_in_date.isoformat(),
        "already_checked_in": already_checked_in,
        "granted": granted,
        "quota_before": record.quota_before,
        # 重复签到时返回实时余额；首次签到等于 record.quota_after
        "quota_remaining": (
            quota_remaining if quota_remaining is not None else record.quota_after
        ),
        "quota_cap": RESUME_QUOTA_CAP,
        # 是否达到上限（达到后仍可签到，只是不再加额度）
        "capped": record.quota_after >= RESUME_QUOTA_CAP,
    }


async def _find_check_in(
    db: AsyncSession, user_id: str, check_in_date: date
) -> QuotaCheckIn | None:
    return await db.scalar(
        select(QuotaCheckIn).where(
            QuotaCheckIn.user_id == user_id,
            QuotaCheckIn.check_in_date == check_in_date,
        )
    )


async def has_checked_in_today(
    db: AsyncSession, user_id: str, *, now: datetime | None = None
) -> bool:
    """今日（Asia/Shanghai 自然日）是否已有签到记录。"""
    return await _find_check_in(db, user_id, shanghai_today(now)) is not None


async def _live_quota(db: AsyncSession, user_id: str) -> int | None:
    return await db.scalar(select(User.quota_remaining).where(User.id == user_id))


async def check_in(db: AsyncSession, user: User) -> dict:
    """每日签到领取简历额度。

    规则：
    - 免费窗口内不开放签到（409 / 30015）；不限额度账号无需签到（409 / 30016）；
    - 每个 Asia/Shanghai 自然日最多成功一次；重复签到幂等返回原记录，不重复加额度；
    - 实发额度 = min(3, 20 - 当前额度)：18 → 加 2，19 → 加 1，已 20 → 加 0 但保留签到记录；
    - 并发安全：`(user_id, check_in_date)` 唯一约束兜底，冲突时回滚并返回已有记录；
      MySQL 下同时用 `SELECT ... FOR UPDATE` 串行化同一用户的签到事务。
    """
    if is_unlimited(user):
        raise ApiError(30016)
    if is_resume_free_active(user):
        raise ApiError(30015)

    user_id = user.id
    today = shanghai_today()
    existing = await _find_check_in(db, user_id, today)
    if existing is not None:
        return _check_in_payload(
            existing,
            already_checked_in=True,
            quota_remaining=await _live_quota(db, user_id),
            granted=0,
        )

    # SQLite 忽略 FOR UPDATE，由唯一约束兜底；MySQL 借此锁住用户行，避免并发重复发放
    await db.refresh(user, with_for_update=True)
    existing = await _find_check_in(db, user_id, today)
    if existing is not None:
        return _check_in_payload(
            existing,
            already_checked_in=True,
            quota_remaining=await _live_quota(db, user_id),
            granted=0,
        )

    quota_before = user.quota_remaining or 0
    granted = min(CHECK_IN_DAILY_GRANT, max(RESUME_QUOTA_CAP - quota_before, 0))
    record = QuotaCheckIn(
        user_id=user_id,
        check_in_date=today,
        quota_before=quota_before,
        quota_granted=granted,
        quota_after=quota_before + granted,
    )
    db.add(record)
    try:
        # 唯一约束在 flush 时生效；失败说明并发请求已先插入
        await db.flush()
    except IntegrityError:
        await db.rollback()
        existing = await _find_check_in(db, user_id, today)
        if existing is None:
            raise
        return _check_in_payload(
            existing,
            already_checked_in=True,
            quota_remaining=await _live_quota(db, user_id),
            granted=0,
        )

    if granted:
        user.quota_remaining = quota_before + granted
    await db.commit()
    return _check_in_payload(
        record,
        already_checked_in=False,
        quota_remaining=quota_before + granted,
        granted=granted,
    )
