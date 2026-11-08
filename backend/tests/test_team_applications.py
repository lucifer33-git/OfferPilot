"""团队招募申请：公开提交防刷、重复提交、管理员读取与状态流转（全离线）。"""

from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.models import TeamApplication, User, UserRole
from tests.helpers import API

TEAM_API = f"{API}/team/applications"

PAYLOAD = {
    "name": "张三",
    "student_id_or_department": "2023110456",
    "roles": ["前端开发", "内容运营"],
    "skills_experience": "两年 React 项目经验，负责组件库与首屏性能优化，熟悉 TypeScript。",
    "weekly_hours": "10-15 小时",
    "contact": "zhangsan@example.com",
    "portfolio_url": "https://github.com/zhangsan",
    "extra_notes": "希望暑假期间参与团队项目。",
}


async def _make_admin(client: AsyncClient, session_factory, phone: str) -> dict:
    from tests.helpers import register_user

    identity = await register_user(client, phone=phone, nickname="管理员")
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == identity["id"]))
        assert user is not None
        user.role = UserRole.SUPER_ADMIN
        await session.commit()
    return identity


async def test_public_submit_success_and_no_public_read(client: AsyncClient):
    response = await client.post(TEAM_API, json=PAYLOAD)
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["status"] == "PENDING"
    assert data["status_label"] == "待处理"
    assert data["id"]

    # 不提供任何公开查询
    listing = await client.get(TEAM_API)
    assert listing.status_code == 401


async def test_submit_rejects_oversize_and_missing_roles(client: AsyncClient):
    too_long = {**PAYLOAD, "skills_experience": "x" * 3001}
    response = await client.post(TEAM_API, json=too_long)
    assert response.status_code == 422
    assert response.json()["code"] == 10001

    no_roles = {**PAYLOAD, "roles": []}
    response = await client.post(TEAM_API, json=no_roles)
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_submit_rejects_obvious_spam(client: AsyncClient):
    spam = {**PAYLOAD, "skills_experience": "a" * 60}
    response = await client.post(TEAM_API, json=spam)
    assert response.status_code == 422
    assert response.json()["code"] == 11001


async def test_duplicate_contact_within_window(client: AsyncClient):
    first = await client.post(TEAM_API, json=PAYLOAD)
    assert first.status_code == 201

    second = await client.post(TEAM_API, json={**PAYLOAD, "name": "张三二次"})
    assert second.status_code == 409
    assert second.json()["code"] == 11002


async def test_submit_is_rate_limited(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "team_application_ip_limit_per_hour", 1)
    first = await client.post(TEAM_API, json=PAYLOAD)
    assert first.status_code == 201

    second = await client.post(
        TEAM_API, json={**PAYLOAD, "contact": "another@example.com"}
    )
    assert second.status_code == 429
    assert second.json()["code"] == 10004
    assert "Retry-After" in second.headers


async def test_admin_list_filter_and_status_update(
    client: AsyncClient, session_factory
):
    created = await client.post(TEAM_API, json=PAYLOAD)
    assert created.status_code == 201
    application_id = created.json()["data"]["id"]

    admin = await _make_admin(client, session_factory, "13900000061")

    listing = await client.get(TEAM_API, headers=admin["headers"])
    assert listing.status_code == 200

    wrong = await client.get(
        TEAM_API, params={"status": "UNKNOWN"}, headers=admin["headers"]
    )
    assert wrong.status_code == 422

    filtered = await client.get(
        TEAM_API, params={"status": "PENDING"}, headers=admin["headers"]
    )
    assert filtered.json()["data"]["total"] >= 1
    assert application_id in [item["id"] for item in filtered.json()["data"]["items"]]
    item = next(
        item for item in filtered.json()["data"]["items"] if item["id"] == application_id
    )
    assert item["contact"] == PAYLOAD["contact"]
    assert item["handled_by"] is None

    updated = await client.patch(
        f"{TEAM_API}/{application_id}",
        json={"status": "CONTACTED"},
        headers=admin["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["status"] == "CONTACTED"
    assert updated.json()["data"]["handled_by"] == admin["id"]

    # 状态筛选应把已联系项移出待处理
    pending = await client.get(
        TEAM_API, params={"status": "PENDING"}, headers=admin["headers"]
    )
    assert application_id not in [item["id"] for item in pending.json()["data"]["items"]]


async def test_admin_update_missing_application(client: AsyncClient, session_factory):
    admin = await _make_admin(client, session_factory, "13900000062")
    response = await client.patch(
        f"{TEAM_API}/not-exist",
        json={"status": "REJECTED"},
        headers=admin["headers"],
    )
    assert response.status_code == 404
    assert response.json()["code"] == 11004


async def test_non_admin_cannot_read(client: AsyncClient, user_factory):
    user = await user_factory(phone="13900000063")
    response = await client.get(TEAM_API, headers=user["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 20008


async def test_status_is_persisted(client: AsyncClient, session_factory):
    created = await client.post(TEAM_API, json=PAYLOAD)
    application_id = created.json()["data"]["id"]
    async with session_factory() as session:
        row = await session.scalar(
            select(TeamApplication).where(TeamApplication.id == application_id)
        )
        assert row is not None
        assert row.status == "PENDING"
