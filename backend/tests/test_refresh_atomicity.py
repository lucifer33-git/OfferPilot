"""刷新令牌轮换原子性测试（M7）：条件更新单赢家 + 后继唯一约束。"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.security import create_refresh_token, new_jti
from app.db.base import Base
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


@pytest_asyncio.fixture
async def file_session_factory(tmp_path):
    """文件型 SQLite + 独立连接，用于构造「两个请求真正并发写」的场景。

    内存库的 StaticPool 会复用同一条连接，无法模拟并发事务；这里按
    `app/db/session.py` 的线上 PRAGMA（WAL + busy_timeout）建独立连接池。
    """
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'refresh-concurrency.db'}",
        poolclass=NullPool,
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _set_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA journal_mode=WAL")
        finally:
            cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_concurrent_refresh_returns_same_tokens_without_revoking(
    file_session_factory, monkeypatch
):
    """同一 refresh 并发两次：只发生一次轮换，两次都拿到可用令牌，不撤销会话。"""
    async with file_session_factory() as db:
        user, original = await _seed(db)
        token = create_refresh_token(user.id, issued_at=original.issued_at, jti=original.jti)

    # 用栅栏把两个请求都卡在「原子占位」之前，确保它们真的同时竞争，
    # 而不是因事件循环调度被串行化。
    barrier = asyncio.Barrier(2)
    claim = auth_service._claim_rotation

    async def synced_claim(db, *, session_id, successor_jti, now):
        await asyncio.wait_for(barrier.wait(), timeout=10)
        return await claim(db, session_id=session_id, successor_jti=successor_jti, now=now)

    monkeypatch.setattr(auth_service, "_claim_rotation", synced_claim)

    async def refresh_once():
        async with file_session_factory() as db:
            return await auth_service.refresh(db, token)

    results = await asyncio.gather(refresh_once(), refresh_once(), return_exceptions=True)
    failures = [result for result in results if isinstance(result, BaseException)]
    assert not failures, failures

    # 并发竞争阶段结束，恢复原实现，避免后续单请求刷新卡在栅栏上
    monkeypatch.setattr(auth_service, "_claim_rotation", claim)

    first, second = results
    assert first.access_token == second.access_token
    assert first.refresh_token == second.refresh_token

    async with file_session_factory() as db:
        rows = (await db.scalars(select(UserSession))).all()
    assert len(rows) == 2
    assert sum(1 for row in rows if row.rotated_at is not None) == 1
    assert all(row.revoked_at is None for row in rows)

    # 返回的新 refresh 必须能继续轮换：若并发误判为重放，此处会 20004
    async with file_session_factory() as db:
        next_pair = await auth_service.refresh(db, first.refresh_token)
    assert next_pair.refresh_token != first.refresh_token
