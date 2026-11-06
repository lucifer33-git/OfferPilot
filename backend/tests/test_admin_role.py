"""管理员角色：users.role 默认值、配置驱动绑定、未注册不失败。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import User, UserRole
from app.services.admin import apply_bootstrap_admin, ensure_admin_bootstrap
from tests.helpers import register_user


def test_apply_bootstrap_admin_promotes_matching_student(monkeypatch):
    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "2025111191")
    user = SimpleNamespace(student_id="2025111191", role=UserRole.USER)
    assert apply_bootstrap_admin(user) is True
    assert user.role == UserRole.ADMIN


def test_apply_bootstrap_admin_ignores_other_or_empty(monkeypatch):
    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "")
    user = SimpleNamespace(student_id="2025111191", role=UserRole.USER)
    assert apply_bootstrap_admin(user) is False
    assert user.role == UserRole.USER

    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "2025111191")
    other = SimpleNamespace(student_id="2026123456", role=UserRole.USER)
    assert apply_bootstrap_admin(other) is False


@pytest.mark.asyncio
async def test_register_defaults_to_user_role(client, session_factory):
    identity = await register_user(client, phone="13900000031")
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == identity["id"]))
    assert user.role == UserRole.USER
    assert user.status == "ACTIVE"


@pytest.mark.asyncio
async def test_ensure_admin_bootstrap_without_registered_account_is_noop(
    session_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "2025111191")
    async with session_factory() as session:
        promoted = await ensure_admin_bootstrap(session)
    assert promoted == 0


@pytest.mark.asyncio
async def test_ensure_admin_bootstrap_promotes_existing_account(
    session_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "2025111191")
    async with session_factory() as session:
        session.add(
            User(
                student_id="2025111191",
                role=UserRole.USER,
                status="ACTIVE",
                password_hash="x",
                nickname="管理员候选人",
            )
        )
        await session.commit()
    async with session_factory() as session:
        promoted = await ensure_admin_bootstrap(session)
    assert promoted == 1
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.student_id == "2025111191"))
    assert user.role == UserRole.ADMIN
