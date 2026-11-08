"""用户反馈：提交入口、防刷/去重、后台学校隔离与状态流转。"""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import settings
from app.models import User, UserFeedback, UserRole
from tests.helpers import API


async def _set_role(session_factory, user_id: str, role: str, school: str | None = None):
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == user_id))
        user.role = role
        if school is not None:
            user.school_code = school
        await session.commit()


async def test_guest_and_logged_user_can_submit(client, session_factory, user_factory):
    guest = await client.post(
        f"{API}/feedback",
        json={
            "type": "PROBLEM_REPORT",
            "content": "游客提交的问题反馈内容",
            "page_path": "/dashboard",
        },
    )
    assert guest.status_code == 200, guest.text
    assert guest.json()["data"]["status"] == "NEW"

    identity = await user_factory(phone="13900000401")
    logged = await client.post(
        f"{API}/feedback",
        json={
            "type": "FEATURE_SUGGESTION",
            "content": "登录用户提交的功能建议内容",
            "contact": "13900000401",
        },
        headers=identity["headers"],
    )
    assert logged.status_code == 200, logged.text
    assert logged.json()["data"]["school_code"] == "SUFE"

    async with session_factory() as session:
        rows = list((await session.scalars(select(UserFeedback))).all())
    assert len(rows) == 2
    assert sorted(row.user_id is None for row in rows) == [False, True]


async def test_duplicate_contact_is_rejected(client, user_factory):
    identity = await user_factory(phone="13900000402")
    payload = {
        "type": "CONTENT_CORRECTION",
        "content": "同一联系方式重复提交的内容",
        "contact": "student@example.com",
    }
    first = await client.post(f"{API}/feedback", json=payload, headers=identity["headers"])
    assert first.status_code == 200, first.text

    second = await client.post(
        f"{API}/feedback",
        json={**payload, "content": "换了一段内容但联系方式相同"},
        headers=identity["headers"],
    )
    assert second.status_code == 409
    assert second.json()["code"] == 11002


async def test_spam_content_is_rejected(client, user_factory):
    identity = await user_factory(phone="13900000403")
    response = await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "刷" * 40},
        headers=identity["headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == 11001


async def test_user_rate_limit_is_enforced(client, user_factory, monkeypatch):
    identity = await user_factory(phone="13900000404")
    monkeypatch.setattr(settings, "feedback_user_limit_per_hour", 1)
    first = await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "第一条正常反馈内容"},
        headers=identity["headers"],
    )
    assert first.status_code == 200, first.text
    second = await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "第二条正常反馈内容"},
        headers=identity["headers"],
    )
    assert second.status_code == 429
    assert second.json()["code"] == 10004


async def test_guest_rate_limit_is_stricter(client, monkeypatch):
    monkeypatch.setattr(settings, "feedback_guest_ip_limit_per_hour", 1)
    first = await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "游客第一条正常反馈"},
    )
    assert first.status_code == 200, first.text
    second = await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "游客第二条正常反馈"},
    )
    assert second.status_code == 429
    assert second.json()["code"] == 10004


async def test_school_admin_only_sees_own_school_feedback(
    client, session_factory, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "")
    sufe_user = await user_factory(phone="13900000410")
    bupt_user = await user_factory(phone="13900000411")
    await _set_role(session_factory, bupt_user["id"], UserRole.USER, "BUPT")

    await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "上财用户提交的反馈内容"},
        headers=sufe_user["headers"],
    )
    await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "北邮用户提交的反馈内容"},
        headers=bupt_user["headers"],
    )

    school_admin = await user_factory(phone="13900000412")
    await _set_role(session_factory, school_admin["id"], UserRole.SCHOOL_ADMIN, "SUFE")

    listed = await client.get(f"{API}/admin/feedback", headers=school_admin["headers"])
    assert listed.status_code == 200, listed.text
    items = listed.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["school_code"] == "SUFE"

    super_admin = await user_factory(phone="13900000413")
    await _set_role(session_factory, super_admin["id"], UserRole.SUPER_ADMIN, "SUFE")
    all_items = await client.get(
        f"{API}/admin/feedback", headers=super_admin["headers"]
    )
    assert len(all_items.json()["data"]["items"]) == 2

    filtered = await client.get(
        f"{API}/admin/feedback?school_code=BUPT", headers=super_admin["headers"]
    )
    assert [item["school_code"] for item in filtered.json()["data"]["items"]] == ["BUPT"]


async def test_status_flow_and_cross_school_patch_is_hidden(
    client, session_factory, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "admin_bootstrap_student_ids", "")
    reporter = await user_factory(phone="13900000420")
    created = await client.post(
        f"{API}/feedback",
        json={"type": "PROBLEM_REPORT", "content": "状态流转测试反馈内容"},
        headers=reporter["headers"],
    )
    feedback_id = created.json()["data"]["id"]

    school_admin = await user_factory(phone="13900000421")
    await _set_role(session_factory, school_admin["id"], UserRole.SCHOOL_ADMIN, "SUFE")

    patched = await client.patch(
        f"{API}/admin/feedback/{feedback_id}",
        json={"status": "PROCESSING"},
        headers=school_admin["headers"],
    )
    assert patched.status_code == 200, patched.text
    data = patched.json()["data"]
    assert data["status"] == "PROCESSING"
    assert data["handled_by"] == school_admin["id"]
    assert data["handled_at"]

    other_admin = await user_factory(phone="13900000422")
    await _set_role(session_factory, other_admin["id"], UserRole.SCHOOL_ADMIN, "BUPT")
    hidden = await client.patch(
        f"{API}/admin/feedback/{feedback_id}",
        json={"status": "RESOLVED"},
        headers=other_admin["headers"],
    )
    assert hidden.status_code == 404
    assert hidden.json()["code"] == 10002

    filtered = await client.get(
        f"{API}/admin/feedback?status=PROCESSING", headers=school_admin["headers"]
    )
    assert filtered.json()["data"]["total"] == 1
