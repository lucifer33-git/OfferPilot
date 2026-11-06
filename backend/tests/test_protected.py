"""受保护接口的 JWT 鉴权测试：`GET /api/v1/users/me`。"""

from __future__ import annotations

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.models import User
from app.utils.context import utcnow

API = "/api/v1/auth"
ME = "/api/v1/users/me"
PHONE = "13800138000"
PASSWORD = "passw0rd123"


async def register(client: AsyncClient, phone: str = PHONE) -> dict:
    code_response = await client.post(
        f"{API}/verification-codes", json={"phone": phone, "scene": "REGISTER"}
    )
    code = code_response.json()["data"]["debug_code"]
    response = await client.post(
        f"{API}/register",
        json={
            "phone": phone,
            "code": code,
            "password": PASSWORD,
            "invite_code": "test-invite-2026",
            "agree_terms": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_me_requires_token(client: AsyncClient):
    response = await client.get(ME)
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == 20001
    assert "Bearer" in response.headers.get("WWW-Authenticate", "")


async def test_me_rejects_other_scheme(client: AsyncClient):
    data = await register(client)
    response = await client.get(
        ME, headers={"Authorization": f"Token {data['tokens']['access_token']}"}
    )
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_me_returns_current_user(client: AsyncClient):
    data = await register(client)
    response = await client.get(ME, headers=auth_header(data["tokens"]["access_token"]))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["user"]["id"] == data["user"]["id"]
    assert body["data"]["user"]["phone"] == "138****8000"
    assert "password" not in str(body).lower()


async def test_me_rejects_refresh_token(client: AsyncClient):
    data = await register(client)
    response = await client.get(ME, headers=auth_header(data["tokens"]["refresh_token"]))
    assert response.status_code == 401
    assert response.json()["code"] == 20002


async def test_me_rejects_expired_access_token(client: AsyncClient):
    data = await register(client)
    expired, _ = create_access_token(
        data["user"]["id"], issued_at=utcnow() - timedelta(minutes=31)
    )
    response = await client.get(ME, headers=auth_header(expired))
    assert response.status_code == 401
    assert response.json()["code"] == 20003


async def test_me_rejects_tampered_token(client: AsyncClient):
    data = await register(client)
    tampered = data["tokens"]["access_token"][:-4] + "AAAA"
    response = await client.get(ME, headers=auth_header(tampered))
    assert response.status_code == 401
    assert response.json()["code"] == 20002


async def test_logout_revokes_access_token(client: AsyncClient):
    data = await register(client)
    access = data["tokens"]["access_token"]

    assert (await client.get(ME, headers=auth_header(access))).status_code == 200

    logout = await client.post(
        f"{API}/logout",
        json={"refresh_token": data["tokens"]["refresh_token"]},
        headers=auth_header(access),
    )
    assert logout.status_code == 200
    assert logout.json()["data"]["revoked_count"] == 1

    after = await client.get(ME, headers=auth_header(access))
    assert after.status_code == 401
    assert after.json()["code"] == 20002


async def test_logout_revokes_session_even_without_bearer(client: AsyncClient):
    """登出按会话撤销：即使未携带 Bearer，access 也立即失效（比契约草案更严）。"""
    data = await register(client)
    logout = await client.post(
        f"{API}/logout", json={"refresh_token": data["tokens"]["refresh_token"]}
    )
    assert logout.status_code == 200

    revoked = await client.get(ME, headers=auth_header(data["tokens"]["access_token"]))
    assert revoked.status_code == 401
    assert revoked.json()["code"] == 20002


async def test_disabled_user_is_rejected(client: AsyncClient, session_factory):
    data = await register(client)
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.phone == PHONE))
        assert user is not None
        user.status = "DISABLED"
        await session.commit()

    response = await client.get(ME, headers=auth_header(data["tokens"]["access_token"]))
    assert response.status_code == 403
    assert response.json()["code"] == 20006


async def test_logout_all_revokes_other_sessions_access(client: AsyncClient):
    first = await register(client)
    login = await client.post(f"{API}/login", json={"phone": PHONE, "password": PASSWORD})
    second = login.json()["data"]

    logout = await client.post(
        f"{API}/logout",
        json={"refresh_token": second["tokens"]["refresh_token"], "logout_all": True},
        headers=auth_header(second["tokens"]["access_token"]),
    )
    assert logout.status_code == 200
    assert logout.json()["data"]["revoked_count"] == 2

    revoked = await client.get(ME, headers=auth_header(first["tokens"]["access_token"]))
    assert revoked.status_code == 401
    assert revoked.json()["code"] == 20002
