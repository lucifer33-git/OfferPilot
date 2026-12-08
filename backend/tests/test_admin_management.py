"""管理员管理接口：仅超级管理员、最后超管保护、审计与 403。"""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import settings
from app.models import AdminRoleAudit, User, UserRole
from tests.helpers import API


async def _set_role(session_factory, user_id: str, role: str):
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == user_id))
        user.role = role
        await session.commit()


async def _user(session_factory, user_id: str) -> User:
    async with session_factory() as session:
        return await session.scalar(select(User).where(User.id == user_id))


async def test_school_admin_and_legacy_admin_are_forbidden(
    client, session_factory, user_factory
):
    school_admin = await user_factory(phone="13900000301")
    await _set_role(session_factory, school_admin["id"], UserRole.SCHOOL_ADMIN)
    response = await client.get(f"{API}/admin/admins", headers=school_admin["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 20008

    # 残留 role=ADMIN 的旧数据：不能 500，最差 403
    legacy = await user_factory(phone="13900000302")
    await _set_role(session_factory, legacy["id"], "ADMIN")
    legacy_response = await client.get(
        f"{API}/admin/admins", headers=legacy["headers"]
    )
    assert legacy_response.status_code == 403
    assert legacy_response.json()["code"] == 20008

    # 普通管理接口（反馈列表）对 SCHOOL_ADMIN 开放，对残留 ADMIN 拒绝
    assert (
        await client.get(f"{API}/admin/feedback", headers=school_admin["headers"])
    ).status_code == 200
    assert (
        await client.get(f"{API}/admin/feedback", headers=legacy["headers"])
    ).status_code == 403


async def test_super_admin_grant_list_and_audit(
    client, session_factory, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_phones", "")
    super_admin = await user_factory(phone="13900000310")
    await _set_role(session_factory, super_admin["id"], UserRole.SUPER_ADMIN)

    target = await user_factory(phone="13900000311")

    granted = await client.put(
        f"{API}/admin/admins/13900000311",
        json={"role": "SCHOOL_ADMIN"},
        headers=super_admin["headers"],
    )
    assert granted.status_code == 200, granted.text
    assert granted.json()["data"]["role"] == UserRole.SCHOOL_ADMIN

    listed = await client.get(f"{API}/admin/admins", headers=super_admin["headers"])
    assert listed.status_code == 200, listed.text
    items = listed.json()["data"]["items"]
    assert [item["role"] for item in items] == [UserRole.SCHOOL_ADMIN, UserRole.SUPER_ADMIN]

    async with session_factory() as session:
        audit = await session.scalar(select(AdminRoleAudit))
    assert audit.action == "GRANT"
    assert audit.old_role == UserRole.USER
    assert audit.new_role == UserRole.SCHOOL_ADMIN
    assert audit.source_ip

    target_user = await _user(session_factory, target["id"])
    assert target_user.role == UserRole.SCHOOL_ADMIN


async def test_last_super_admin_cannot_be_demoted_or_revoked(
    client, session_factory, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_phones", "")
    super_admin = await user_factory(phone="13900000320")
    await _set_role(session_factory, super_admin["id"], UserRole.SUPER_ADMIN)

    demote = await client.put(
        f"{API}/admin/admins/13900000320",
        json={"role": "SCHOOL_ADMIN"},
        headers=super_admin["headers"],
    )
    assert demote.status_code == 409
    assert demote.json()["code"] == 90003

    revoke = await client.delete(
        f"{API}/admin/admins/13900000320", headers=super_admin["headers"]
    )
    assert revoke.status_code == 409
    assert revoke.json()["code"] == 90003

    current = await _user(session_factory, super_admin["id"])
    assert current.role == UserRole.SUPER_ADMIN


async def test_revoke_admin_keeps_account(
    client, session_factory, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_phones", "")
    actor = await user_factory(phone="13900000330")
    await _set_role(session_factory, actor["id"], UserRole.SUPER_ADMIN)

    target = await user_factory(phone="13900000331")
    await _set_role(session_factory, target["id"], UserRole.SCHOOL_ADMIN)

    revoked = await client.delete(
        f"{API}/admin/admins/13900000331", headers=actor["headers"]
    )
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["data"]["role"] == UserRole.USER

    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == target["id"]))
        assert user is not None
        assert user.role == UserRole.USER


async def test_grant_unregistered_phone_returns_404(
    client, session_factory, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_phones", "")
    actor = await user_factory(phone="13900000340")
    await _set_role(session_factory, actor["id"], UserRole.SUPER_ADMIN)

    response = await client.put(
        f"{API}/admin/admins/13999999999",
        json={"role": "SCHOOL_ADMIN"},
        headers=actor["headers"],
    )
    assert response.status_code == 404
    assert response.json()["code"] == 30002
