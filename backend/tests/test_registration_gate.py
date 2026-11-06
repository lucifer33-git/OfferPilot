"""公测注册闸门：总开关关闭、名额满额（全离线）。"""

from __future__ import annotations

from httpx import AsyncClient

from app.core.config import settings
from tests.helpers import API, PASSWORD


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
            "agree_terms": True,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["code"] == 0
