"""修改密码与更新日志接口测试。"""

from __future__ import annotations

import json

import pytest

from tests.helpers import PASSWORD

API = "/api/v1"


async def _login(client, phone: str, password: str):
    return await client.post(
        f"{API}/auth/login", json={"phone": phone, "password": password}
    )


@pytest.mark.asyncio
async def test_change_password_rejects_wrong_old(client, user_factory):
    me = await user_factory(phone="13900000301")
    response = await client.put(
        f"{API}/users/me/password",
        json={"old_password": "wrongpass1", "new_password": "newpass123"},
        headers=me["headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == 30017


@pytest.mark.asyncio
async def test_change_password_rejects_same_password(client, user_factory):
    me = await user_factory(phone="13900000302")
    response = await client.put(
        f"{API}/users/me/password",
        json={"old_password": PASSWORD, "new_password": PASSWORD},
        headers=me["headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == 30018


@pytest.mark.asyncio
async def test_change_password_rejects_weak_password(client, user_factory):
    me = await user_factory(phone="13900000303")
    response = await client.put(
        f"{API}/users/me/password",
        json={"old_password": PASSWORD, "new_password": "abcdefghij"},
        headers=me["headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == 30004


@pytest.mark.asyncio
async def test_change_password_revokes_all_sessions(client, user_factory):
    phone = "13900000304"
    me = await user_factory(phone=phone)

    response = await client.put(
        f"{API}/users/me/password",
        json={"old_password": PASSWORD, "new_password": "newpass123"},
        headers=me["headers"],
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["changed"] is True
    assert data["revoked_sessions"] >= 1

    # 旧 access 立即失效
    me_response = await client.get(f"{API}/users/me", headers=me["headers"])
    assert me_response.status_code == 401
    assert me_response.json()["code"] == 20002

    # 旧密码不能再登录，新密码可以
    old_login = await _login(client, phone, PASSWORD)
    assert old_login.status_code == 401
    assert old_login.json()["code"] == 20005

    new_login = await _login(client, phone, "newpass123")
    assert new_login.status_code == 200, new_login.text


@pytest.mark.asyncio
async def test_change_password_is_throttled_after_repeated_failures(
    client, user_factory, monkeypatch
):
    """旧密码连续输错达到阈值后锁定，避免在线爆破。"""
    from app.core.config import settings

    monkeypatch.setattr(settings, "login_max_failures", 2)
    monkeypatch.setattr(settings, "login_lock_seconds", 900)
    me = await user_factory(phone="13900000305")

    for _ in range(2):
        response = await client.put(
            f"{API}/users/me/password",
            json={"old_password": "wrongpass1", "new_password": "newpass123"},
            headers=me["headers"],
        )
        assert response.status_code == 422
        assert response.json()["code"] == 30017

    locked = await client.put(
        f"{API}/users/me/password",
        json={"old_password": "wrongpass1", "new_password": "newpass123"},
        headers=me["headers"],
    )
    assert locked.status_code == 429
    assert locked.json()["code"] == 20010


@pytest.mark.asyncio
async def test_changelog_is_public_and_sorted(client):
    response = await client.get(f"{API}/changelog")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["latest_version"] == "1.0.0"
    assert data["items"]
    # 老版本条目必须保留，跨版本进来的用户仍能看到历史
    versions = [item["version"] for item in data["items"]]
    assert "0.3.1" in versions
    assert "0.3.0" in versions
    released = [item["released_at"] for item in data["items"]]
    assert released == sorted(released, reverse=True)
    assert data["items"][0]["version"] == data["latest_version"]
    for entry in data["items"][0]["entries"]:
        assert entry["type"] in {"feature", "fix", "improvement"}
        assert entry["text"]
    # 面向用户的文案不出现实现细节
    latest_text = json.dumps(data["items"][0], ensure_ascii=False)
    for banned in ("httpcore", "KaTeX", "60010", "错误码"):
        assert banned not in latest_text
