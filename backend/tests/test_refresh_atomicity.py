"""刷新令牌轮换原子性测试（M7）：条件更新单赢家 + 后继唯一约束。"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.security import create_refresh_token, new_jti
from app.models import User, UserSession, UserStatus
from app.services import auth as auth_service
from app.utils.context import utcnow


async def _seed(db: AsyncSession) -> tuple[User, UserSession]:
    now = utcnow()
    user = User(
        phone="13800138011",
        password_hash="not-used-in-this-test",
        nickname="原子性测试",
        status=UserStatus.ACTIVE,
        entitlement_type="STANDARD",
        quota_remaining=10,
    )
    db.add(user)
    await db.flush()

    original = UserSession(
        user_id=user.id,
        jti=new_jti(),
        access_jti=new_jti(),
        issued_at=now,
        expires_at=now + timedelta(seconds=settings.refresh_token_ttl_seconds),
    )
    db.add(original)
    await db.commit()
    return user, original


async def test_rotation_claim_only_has_one_winner(session_factory: async_sessionmaker):
    """同一旧会话的两次原子占位：第一次成功，第二次必须影响 0 行。"""
    now = utcnow()

    async with session_factory() as first_db:
        _, original = await _seed(first_db)
        assert (
            await auth_service._claim_rotation(
                first_db, session_id=original.id, successor_jti="successor-winner", now=now
            )
            is True
        )
        await first_db.commit()
        original_id = original.id

    async with session_factory() as second_db:
        assert (
            await auth_service._claim_rotation(
                second_db, session_id=original_id, successor_jti="successor-loser", now=now
            )
            is False
        )
        await second_db.rollback()

    async with session_factory() as db:
        row = await db.scalar(select(UserSession).where(UserSession.id == original_id))
        assert row is not None
        assert row.rotated_at is not None
        assert row.replaced_by == "successor-winner"


async def test_replaced_by_unique_constraint(session_factory: async_sessionmaker):
    """退出并发窗口后，数据库唯一约束仍禁止两条会话指向同一后继。"""
    async with session_factory() as db:
        user, _ = await _seed(db)
        now = utcnow()
        db.add_all(
            [
                UserSession(
                    user_id=user.id,
                    jti=new_jti(),
                    access_jti=new_jti(),
                    issued_at=now,
                    expires_at=now + timedelta(seconds=settings.refresh_token_ttl_seconds),
                    rotated_at=now,
                    replaced_by="shared-successor",
                ),
                UserSession(
                    user_id=user.id,
                    jti=new_jti(),
                    access_jti=new_jti(),
                    issued_at=now,
                    expires_at=now + timedelta(seconds=settings.refresh_token_ttl_seconds),
                    rotated_at=now,
                    replaced_by="shared-successor",
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


async def test_repeated_refresh_reuses_single_successor(session_factory: async_sessionmaker):
    """宽限期内重复提交旧令牌：返回同一组令牌，且库中只多出一条后继。"""
    async with session_factory() as db:
        user, original = await _seed(db)
        token = create_refresh_token(
            user.id, issued_at=original.issued_at, jti=original.jti
        )

    async with session_factory() as db:
        first = await auth_service.refresh(db, token)
    async with session_factory() as db:
        again = await auth_service.refresh(db, token)

    assert first.refresh_token == again.refresh_token
    assert first.access_token == again.access_token

    async with session_factory() as db:
        rows = (await db.scalars(select(UserSession))).all()
    assert len(rows) == 2
    assert sum(1 for row in rows if row.replaced_by is not None) == 1
