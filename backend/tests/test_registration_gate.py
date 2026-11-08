"""公测注册闸门：总开关关闭、名额满额（全离线）。"""

from __future__ import annotations

from httpx import AsyncClient

from app.core.config import settings
from tests.helpers import API, INVITE_CODE, PASSWORD


async def _issue_code(client: AsyncClient, phone: str) -> str:
    response = await client.post(
        f"{API}/auth/verification-codes", json={"phone": phone, "scene": "REGISTER"}
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]["debug_code"]


async def test_registration_closed_rejects_code_and_register(client, monkeypatch):
    monkeypatch.setattr(settings, "registration_open", False)
    phone = "13900000201"

    code_response = await client.post(
        f"{API}/auth/verification-codes", json={"phone": phone, "scene": "REGISTER"}
    )
    assert code_response.status_code == 403
    assert code_response.json()["code"] == 30010

    register_response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": phone,
            "code": "123456",
            "password": PASSWORD,
            "nickname": "关闭期用户",
            "invite_code": INVITE_CODE,
            "agree_terms": True,
        },
    )
    assert register_response.status_code == 403
    assert register_response.json()["code"] == 30010
    assert "暂未开放" in register_response.json()["message"]


async def test_beta_seat_limit_rejects_when_full(client, user_factory, monkeypatch):
    await user_factory(phone="13900000202")
    monkeypatch.setattr(settings, "beta_seat_limit", 1)

    phone = "13900000203"
    code = await _issue_code(client, phone)
    response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": phone,
            "code": code,
            "password": PASSWORD,
            "nickname": "超额用户",
            "invite_code": INVITE_CODE,
            "agree_terms": True,
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == 30011
    assert "名额已满" in response.json()["message"]


async def test_registration_allowed_when_gate_open_and_seat_available(
    client, monkeypatch
):
    monkeypatch.setattr(settings, "registration_open", True)
    monkeypatch.setattr(settings, "beta_seat_limit", 1)

    phone = "13900000204"
    code = await _issue_code(client, phone)
    response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": phone,
            "code": code,
            "password": PASSWORD,
            "nickname": "正常用户",
            "invite_code": INVITE_CODE,
            "agree_terms": True,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["code"] == 0


async def test_invite_code_is_required(client, monkeypatch):
    phone = "13900000205"
    code = await _issue_code(client, phone)
    base = {
        "phone": phone,
        "code": code,
        "password": PASSWORD,
        "nickname": "无邀请码",
        "agree_terms": True,
    }

    missing = await client.post(f"{API}/auth/register", json=base)
    assert missing.status_code == 403
    assert missing.json()["code"] == 30012
    assert "邀请码" in missing.json()["message"]

    wrong = await client.post(
        f"{API}/auth/register", json={**base, "invite_code": "not-a-code"}
    )
    assert wrong.status_code == 403
    assert wrong.json()["code"] == 30012


async def test_disabled_invite_code_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "beta_invite_codes_disabled", INVITE_CODE)
    phone = "13900000206"
    code = await _issue_code(client, phone)
    response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": phone,
            "code": code,
            "password": PASSWORD,
            "nickname": "停用邀请码",
            "invite_code": INVITE_CODE,
            "agree_terms": True,
        },
    )
    assert response.status_code == 403
    # 停用与无效使用不同错误码，便于前端提示「邀请码已停用」
    assert response.json()["code"] == 30013


STATUS_FIELDS = {
    "registration_open",
    "seat_limit",
    "registered_users",
    "seats_remaining",
    "invite_code_required",
    "default_school_code",
    "schools",
}


async def test_registration_status_is_public_and_aggregate_only(
    client, user_factory, monkeypatch
):
    await user_factory(phone="13900000210")
    await user_factory(phone="13900000211")
    monkeypatch.setattr(settings, "beta_seat_limit", 1000)
    monkeypatch.setattr(settings, "registration_open", True)

    response = await client.get(f"{API}/auth/registration-status")
    assert response.status_code == 200
    assert response.json()["code"] == 0

    data = response.json()["data"]
    # 字段集合固定：不夹带任何用户信息或内部标识
    assert set(data) == STATUS_FIELDS
    assert data["registration_open"] is True
    assert data["seat_limit"] == 1000
    assert data["registered_users"] == 2
    assert data["seats_remaining"] == 998
    assert data["invite_code_required"] is True
    assert data["default_school_code"] == "SUFE"
    # 分校名额：三所学校各自独立返回，前端据 school_code 显示「本校剩余」
    school_codes = {item["school_code"] for item in data["schools"]}
    assert school_codes == {"SUFE", "BUPT", "WHUT"}
    for item in data["schools"]:
        assert set(item) == {
            "school_code",
            "school_name",
            "seat_limit",
            "registered_users",
            "seats_remaining",
            "invite_code_prefix",
        }


async def test_registration_status_reflects_closed_and_full_seats(
    client, user_factory, monkeypatch
):
    await user_factory(phone="13900000212")
    monkeypatch.setattr(settings, "registration_open", False)
    monkeypatch.setattr(settings, "beta_seat_limit", 1)

    response = await client.get(f"{API}/auth/registration-status")
    data = response.json()["data"]
    assert data["registration_open"] is False
    assert data["seat_limit"] == 1
    assert data["registered_users"] == 1
    # 上限被调低 / 名额已满时剩余量按 0 兜底，不返回负数
    assert data["seats_remaining"] == 0


async def test_registration_status_unlimited_seats_returns_null(client, monkeypatch):
    monkeypatch.setattr(settings, "beta_seat_limit", 0)

    response = await client.get(f"{API}/auth/registration-status")
    data = response.json()["data"]
    assert data["seat_limit"] == 0
    assert data["seats_remaining"] is None


async def test_registration_status_is_rate_limited_per_ip(client, monkeypatch):
    monkeypatch.setattr(settings, "registration_status_ip_limit_per_minute", 1)

    first = await client.get(f"{API}/auth/registration-status")
    assert first.status_code == 200

    second = await client.get(f"{API}/auth/registration-status")
    assert second.status_code == 429
    assert second.json()["code"] == 10004
    assert "Retry-After" in second.headers


async def test_invite_code_is_case_insensitive_and_multiple_codes(client, monkeypatch):
    monkeypatch.setattr(settings, "beta_invite_codes", "Alpha-Code,Beta-Code")
    phone = "13900000207"
    code = await _issue_code(client, phone)
    response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": phone,
            "code": code,
            "password": PASSWORD,
            "nickname": "备用邀请码",
            "invite_code": " beta-code ",
            "agree_terms": True,
        },
    )
    assert response.status_code == 201, response.text
