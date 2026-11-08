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


async def test_my_feedback_requires_login(client):
    response = await client.get(f"{API}/feedback/mine")
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_my_feedback_only_returns_own_records(client, user_factory):
    alice = await user_factory(phone="13900000430")
    bob = await user_factory(phone="13900000431")

    await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "用户甲的反馈内容"},
        headers=alice["headers"],
    )
    await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "用户乙的反馈内容"},
        headers=bob["headers"],
    )
    # 游客反馈不属于任何账号，不能出现在登录用户的「我的反馈」中
    await client.post(
        f"{API}/feedback",
        json={"type": "OTHER", "content": "游客提交的反馈内容"},
    )

    alice_list = await client.get(f"{API}/feedback/mine", headers=alice["headers"])
    assert alice_list.status_code == 200, alice_list.text
    data = alice_list.json()["data"]
    assert data["total"] == 1
    assert all(item["user_id"] == alice["id"] for item in data["items"])
    assert [item["content"] for item in data["items"]] == ["用户甲的反馈内容"]

    bob_list = await client.get(f"{API}/feedback/mine", headers=bob["headers"])
    bob_data = bob_list.json()["data"]
    assert bob_data["total"] == 1
    assert [item["content"] for item in bob_data["items"]] == ["用户乙的反馈内容"]


async def test_my_feedback_pagination_and_status_filter(
    client, session_factory, user_factory
):
    identity = await user_factory(phone="13900000432")
    for index in range(3):
        created = await client.post(
            f"{API}/feedback",
            json={"type": "OTHER", "content": f"分页测试反馈内容第 {index} 条"},
            headers=identity["headers"],
        )
        assert created.status_code == 200, created.text

    first = await client.get(
        f"{API}/feedback/mine?page=1&page_size=2", headers=identity["headers"]
    )
    data = first.json()["data"]
    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert data["has_next"] is True

    second = await client.get(
        f"{API}/feedback/mine?page=2&page_size=2", headers=identity["headers"]
    )
    second_data = second.json()["data"]
    assert len(second_data["items"]) == 1
    assert second_data["has_next"] is False

    beyond = await client.get(
        f"{API}/feedback/mine?page=3&page_size=2", headers=identity["headers"]
    )
    beyond_data = beyond.json()["data"]
    assert beyond_data["items"] == []
    assert beyond_data["total"] == 3
    assert beyond_data["has_next"] is False

    # 把其中一条改为已解决，状态筛选只影响本人数据
    async with session_factory() as session:
        row = await session.scalar(
            select(UserFeedback).where(UserFeedback.user_id == identity["id"])
        )
        row.status = "RESOLVED"
        await session.commit()

    filtered = await client.get(
        f"{API}/feedback/mine?status=NEW", headers=identity["headers"]
    )
    assert filtered.json()["data"]["total"] == 2

    for query in ("page=0", "page_size=51", "page_size=0"):
        invalid = await client.get(
            f"{API}/feedback/mine?{query}", headers=identity["headers"]
        )
        assert invalid.status_code == 422, query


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
