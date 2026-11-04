"""验证码服务：签发、冷却、日限额、一次性校验。"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.core.security import constant_time_equals, random_numeric_code, sha256_hex
from app.models import VerificationCode
from app.utils.context import start_of_today_cst, utcnow

SCENE_REGISTER = "REGISTER"
MAX_ATTEMPTS = 5


async def issue_code(db: AsyncSession, *, phone: str, scene: str) -> str:
    """签发验证码并返回明文（仅用于调试环境回显与短信网关投递）。"""
    now = utcnow()
    last = await db.scalar(
        select(VerificationCode)
        .where(VerificationCode.phone == phone, VerificationCode.scene == scene)
        .order_by(VerificationCode.created_at.desc())
        .limit(1)
    )
    if last is not None:
        elapsed = (now - last.created_at).total_seconds()
        if elapsed < settings.verification_code_cooldown_seconds:
            retry_after = int(settings.verification_code_cooldown_seconds - elapsed) + 1
            raise ApiError(10004, headers={"Retry-After": str(retry_after)})

    used_today = await db.scalar(
        select(func.count())
        .select_from(VerificationCode)
        .where(VerificationCode.phone == phone, VerificationCode.created_at >= start_of_today_cst())
    )
    if (used_today or 0) >= settings.verification_code_daily_limit:
        raise ApiError(10004, headers={"Retry-After": "86400"})

    code = random_numeric_code(6)
    db.add(
        VerificationCode(
            phone=phone,
            scene=scene,
            code_hash=sha256_hex(code),
            expires_at=now + timedelta(seconds=settings.verification_code_ttl_seconds),
        )
    )
    await db.commit()
    return code


async def consume_code(
    db: AsyncSession, *, phone: str, scene: str, code: str, commit: bool = True
) -> None:
    """校验并作废验证码；失败时累计尝试次数，超过 5 次直接作废。

    `commit=False` 供注册等业务在同一事务内调用：业务写失败回滚时验证码一并恢复，
    避免「业务校验未通过却把验证码烧掉」。
    """
    now = utcnow()
    record = await db.scalar(
        select(VerificationCode)
        .where(
            VerificationCode.phone == phone,
            VerificationCode.scene == scene,
            VerificationCode.consumed_at.is_(None),
        )
        .order_by(VerificationCode.created_at.desc())
        .limit(1)
    )
    if record is None or record.expires_at <= now:
        raise ApiError(20007)

    if record.attempts >= MAX_ATTEMPTS:
        record.consumed_at = now
        await db.commit()
        raise ApiError(20007)

    if not constant_time_equals(record.code_hash, sha256_hex(code)):
        record.attempts += 1
        if record.attempts >= MAX_ATTEMPTS:
            record.consumed_at = now
        await db.commit()
        raise ApiError(20007)

    record.consumed_at = now
    if commit:
        await db.commit()
