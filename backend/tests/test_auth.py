"""登录注册接口测试（覆盖 docs/api/10-auth.md §12 的核心用例）。"""

from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.models import User, VerificationCode

API = "/api/v1/auth"
PHONE = "13800138000"
PASSWORD = "passw0rd123"


async def send_code(client: AsyncClient, phone: str = PHONE) -> str:
    response = await client.post(
        f"{API}/verification-codes", json={"phone": phone, "scene": "REGISTER"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0
    return body["data"]["debug_code"]


async def register(
    client: AsyncClient,
    *,
    phone: str = PHONE,
    password: str = PASSWORD,
    nickname: str | None = None,
    code: str | None = None,
):
    code = code or await send_code(client, phone)
    payload: dict[str, object] = {
        "phone": phone,
        "code": code,
        "password": password,
        "invite_code": "test-invite-2026",
        "agree_terms": True,
    }
    if nickname is not None:
        payload["nickname"] = nickname
    return await client.post(f"{API}/register", json=payload)


async def login(client: AsyncClient, *, phone: str = PHONE, password: str = PASSWORD):
    return await client.post(f"{API}/login", json={"phone": phone, "password": password})


# ---------------------------------------------------------------- 注册


async def test_register_success(client: AsyncClient):
    response = await register(client, nickname="小明")
    assert response.status_code == 201, response.text

    body = response.json()
    assert body["code"] == 0
    assert body["data"]["user"]["phone"] == "138****8000"
    assert body["data"]["user"]["nickname"] == "小明"
    assert body["data"]["user"]["status"] == "ACTIVE"
    assert body["data"]["tokens"]["token_type"] == "Bearer"
    assert body["data"]["tokens"]["expires_in"] == settings.access_token_ttl_seconds
    assert response.headers["Location"].endswith("/api/v1/users/me")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-API-Version"] == "v1"


async def test_register_duplicate_phone(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "verification_code_cooldown_seconds", 0)
    first = await register(client)
    assert first.status_code == 201

    second = await register(client)
    assert second.status_code == 409
    assert second.json()["code"] == 30001


async def test_register_wrong_code(client: AsyncClient):
    code = await send_code(client)
    wrong = "000000" if code != "000000" else "111111"
    response = await register(client, code=wrong)
    assert response.status_code == 422
    assert response.json()["code"] == 20007


async def test_verification_code_single_use(client: AsyncClient):
    code = await send_code(client, "13900139000")
    first = await register(client, phone="13900139000", code=code)
    assert first.status_code == 201

    second = await register(client, phone="13700137000", code=code)
    assert second.status_code == 422
    assert second.json()["code"] == 20007


async def test_register_weak_password(client: AsyncClient):
    for index, weak in enumerate(("12345678", "abcdefgh", PHONE)):
        phone = f"1360013600{index}"
        response = await register(client, phone=phone, password=weak)
        assert response.status_code == 422, (weak, response.text)
        assert response.json()["code"] == 30004


async def test_register_requires_agreement(client: AsyncClient):
    code = await send_code(client)
    response = await client.post(
        f"{API}/register",
        json={"phone": PHONE, "code": code, "password": PASSWORD, "agree_terms": False},
    )
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_register_rejects_unknown_field(client: AsyncClient):
    code = await send_code(client)
    response = await client.post(
        f"{API}/register",
        json={
            "phone": PHONE,
            "code": code,
            "password": PASSWORD,
            "agree_terms": True,
            "email": "a@example.com",
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == 10001
    assert any(err["field"] == "email" for err in body["data"]["errors"])


async def test_verification_code_cooldown(client: AsyncClient):
    first = await client.post(
        f"{API}/verification-codes", json={"phone": PHONE, "scene": "REGISTER"}
    )
    assert first.status_code == 200

    second = await client.post(
        f"{API}/verification-codes", json={"phone": PHONE, "scene": "REGISTER"}
    )
    assert second.status_code == 429
    assert second.json()["code"] == 10004
    assert "Retry-After" in second.headers


# ---------------------------------------------------------------- 登录


async def test_login_success(client: AsyncClient):
    await register(client)
    response = await login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["user"]["phone"] == "138****8000"
    assert body["data"]["tokens"]["access_token"]


async def test_login_errors_are_indistinguishable(client: AsyncClient):
    await register(client)

    wrong_password = await login(client, password="passw0rd999")
    unknown_phone = await login(client, phone="13500135000", password="passw0rd999")

    assert wrong_password.status_code == unknown_phone.status_code == 401
    left = wrong_password.json()
    right = unknown_phone.json()
    assert left["code"] == right["code"] == 20005
    assert left["message"] == right["message"]
    assert left["data"] is None and right["data"] is None


async def test_login_disabled_account(client: AsyncClient, session_factory):
    await register(client)
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.phone == PHONE))
        assert user is not None
        user.status = "DISABLED"
        await session.commit()

    response = await login(client)
    assert response.status_code == 403
    assert response.json()["code"] == 20006


async def test_login_lockout_after_repeated_failures(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "login_ip_limit_per_minute", 1000)
    await register(client)

    for _ in range(settings.login_max_failures):
        response = await login(client, password="passw0rd999")
        assert response.status_code == 401

    locked = await login(client)
    assert locked.status_code == 429
    assert locked.json()["code"] == 20010
    assert "Retry-After" in locked.headers


async def test_login_lockout_is_scoped_to_source_ip(client: AsyncClient, monkeypatch):
    """同一来源连错 10 次只锁该来源；受害者换来源仍可正常登录。"""
    monkeypatch.setattr(settings, "login_ip_limit_per_minute", 1000)
    # 让测试可以通过 X-Forwarded-For 模拟不同来源
    monkeypatch.setattr(settings, "trusted_proxy_ips", "127.0.0.1")
    await register(client)

    attacker = {"X-Forwarded-For": "203.0.113.9"}
    for _ in range(settings.login_max_failures):
        response = await client.post(
            f"{API}/login",
            json={"phone": PHONE, "password": "passw0rd999"},
            headers=attacker,
        )
        assert response.status_code == 401

    locked = await client.post(
        f"{API}/login", json={"phone": PHONE, "password": PASSWORD}, headers=attacker
    )
    assert locked.status_code == 429
    assert locked.json()["code"] == 20010

    # 同一手机号、来自另一来源且密码正确：不应被攻击者的失败计数锁死
    victim = await client.post(
        f"{API}/login",
        json={"phone": PHONE, "password": PASSWORD},
        headers={"X-Forwarded-For": "198.51.100.7"},
    )
    assert victim.status_code == 200, victim.text


# ---------------------------------------------------------------- 刷新与登出


async def test_refresh_rotates_and_grace_window(client: AsyncClient):
    registered = (await register(client)).json()["data"]["tokens"]

    first = await client.post(f"{API}/refresh", json={"refresh_token": registered["refresh_token"]})
    assert first.status_code == 200
    rotated = first.json()["data"]
    assert rotated["refresh_token"] != registered["refresh_token"]

    # 宽限期内重复提交旧令牌：返回同一组新令牌，不判为攻击
    again = await client.post(f"{API}/refresh", json={"refresh_token": registered["refresh_token"]})
    assert again.status_code == 200
    assert again.json()["data"]["refresh_token"] == rotated["refresh_token"]
    assert again.json()["data"]["access_token"] == rotated["access_token"]


async def test_refresh_replay_after_grace_but_successor_unused_is_idempotent(
    client: AsyncClient, monkeypatch
):
    """超宽限重放旧令牌，但新令牌从未被使用：按响应丢失后的重试处理，不踢人。"""
    registered = (await register(client)).json()["data"]["tokens"]
    monkeypatch.setattr(settings, "refresh_grace_seconds", -1)

    rotated = (
        await client.post(f"{API}/refresh", json={"refresh_token": registered["refresh_token"]})
    ).json()["data"]

    retried = await client.post(
        f"{API}/refresh", json={"refresh_token": registered["refresh_token"]}
    )
    assert retried.status_code == 200, retried.text
    assert retried.json()["data"]["refresh_token"] == rotated["refresh_token"]
    assert retried.json()["data"]["access_token"] == rotated["access_token"]

    # 会话未撤销：后继令牌仍可正常轮换
    after = await client.post(f"{API}/refresh", json={"refresh_token": rotated["refresh_token"]})
    assert after.status_code == 200
    assert after.json()["data"]["refresh_token"] != rotated["refresh_token"]


async def test_refresh_reuse_after_successor_used_revokes_all(client: AsyncClient, monkeypatch):
    """新令牌已被实际使用后，旧令牌再现：判定泄露，撤销全部会话。"""
    registered = (await register(client)).json()["data"]["tokens"]
    monkeypatch.setattr(settings, "refresh_grace_seconds", -1)

    first = (
        await client.post(f"{API}/refresh", json={"refresh_token": registered["refresh_token"]})
    ).json()["data"]
    # 让后继令牌被真正使用一次：轮换链前进到第二代
    second = (
        await client.post(f"{API}/refresh", json={"refresh_token": first["refresh_token"]})
    ).json()["data"]

    reused = await client.post(
        f"{API}/refresh", json={"refresh_token": registered["refresh_token"]}
    )
    assert reused.status_code == 401
    assert reused.json()["code"] == 20004

    # 全部会话已被撤销，最新刷新令牌同样失效
    after = await client.post(f"{API}/refresh", json={"refresh_token": second["refresh_token"]})
    assert after.status_code == 401
    assert after.json()["code"] == 20004


async def test_access_token_cannot_be_used_as_refresh(client: AsyncClient):
    tokens = (await register(client)).json()["data"]["tokens"]
    response = await client.post(f"{API}/refresh", json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401
    assert response.json()["code"] == 20002


async def test_logout_is_idempotent(client: AsyncClient):
    tokens = (await register(client)).json()["data"]["tokens"]

    first = await client.post(f"{API}/logout", json={"refresh_token": tokens["refresh_token"]})
    assert first.status_code == 200
    assert first.json()["data"]["revoked_count"] == 1

    again = await client.post(f"{API}/logout", json={"refresh_token": tokens["refresh_token"]})
    assert again.status_code == 200
    assert again.json()["data"]["revoked_count"] == 0

    refreshed = await client.post(f"{API}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 401
    assert refreshed.json()["code"] == 20004


async def test_logout_all_sessions(client: AsyncClient):
    first_session = (await register(client)).json()["data"]["tokens"]
    second_session = (await login(client)).json()["data"]["tokens"]

    response = await client.post(
        f"{API}/logout",
        json={"refresh_token": first_session["refresh_token"], "logout_all": True},
    )
    assert response.status_code == 200
    assert response.json()["data"]["revoked_count"] == 2

    refreshed = await client.post(
        f"{API}/refresh", json={"refresh_token": second_session["refresh_token"]}
    )
    assert refreshed.status_code == 401


# ---------------------------------------------------------------- 信封与追踪


async def test_envelope_and_request_id(client: AsyncClient):
    response = await client.request("GET", f"{API}/refresh", json={"refresh_token": "x" * 20})
    body = response.json()
    assert {"code", "message", "data", "request_id", "server_time"} <= body.keys()
    assert response.headers["X-Request-Id"] == body["request_id"]

    traced = await client.post(
        f"{API}/login",
        json={"phone": PHONE, "password": PASSWORD},
        headers={"X-Request-Id": "trace-123"},
    )
    assert traced.headers["X-Request-Id"] == "trace-123"


# ---------------------------------------------------------------- 验证码与业务校验顺序


async def test_weak_password_does_not_burn_verification_code(client: AsyncClient):
    """密码不合规时验证码保持可用，用户改密码后可直接重试。"""
    code = await send_code(client)

    weak = await register(client, password="12345678", code=code)
    assert weak.status_code == 422
    assert weak.json()["code"] == 30004

    retried = await register(client, code=code)
    assert retried.status_code == 201, retried.text


async def test_duplicate_phone_does_not_consume_code(
    client: AsyncClient, session_factory, monkeypatch
):
    """手机号已注册时不应消费验证码（避免 60 秒冷却期内无法重试）。"""
    monkeypatch.setattr(settings, "verification_code_cooldown_seconds", 0)
    await register(client)

    code = await send_code(client)
    duplicate = await register(client, code=code)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == 30001

    async with session_factory() as session:
        record = await session.scalar(
            select(VerificationCode)
            .where(VerificationCode.phone == PHONE)
            .order_by(VerificationCode.created_at.desc())
        )
        assert record is not None
        assert record.consumed_at is None
