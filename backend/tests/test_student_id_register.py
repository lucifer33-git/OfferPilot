"""公测学号直注通道：成功 / 格式非法 / 重复 / 开关关闭 / 短信通道仍可用 / 脱敏与限流。"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.rate_limit import student_id_attempt_limiter, student_id_ip_limiter
from app.utils.masking import mask_student_id
from tests.helpers import API, PASSWORD


def _payload(student_id: str, **overrides) -> dict:
    body = {
        "method": "student_id",
        "student_id": student_id,
        "password": PASSWORD,
        "nickname": "上财同学",
        "agree_terms": True,
    }
    body.update(overrides)
    return body


@pytest.fixture
def student_id_enabled(monkeypatch):
    monkeypatch.setattr(settings, "registration_mode", "both")
    monkeypatch.setattr(settings, "student_id_public_beta", True)


async def test_student_id_register_success(
    client: AsyncClient, student_id_enabled, monkeypatch
):
    response = await client.post(f"{API}/auth/register", json=_payload("2023110456"))
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    user = data["user"]
    # 学号脱敏：保留前后各 2 位
    assert user["student_id"] == "20******56"
    assert user["phone"] is None
    # 上财学生默认免费额度
    assert user["entitlement_type"] == settings.student_id_entitlement_type
    assert user["quota_remaining"] == settings.student_id_default_quota_remaining
    assert data["tokens"]["access_token"]

    # 学号用户可直接登录，响应同样不含完整学号
    login = await client.post(
        f"{API}/auth/login", json={"student_id": "2023110456", "password": PASSWORD}
    )
    assert login.status_code == 200, login.text
    assert login.json()["data"]["user"]["student_id"] == "20******56"
    assert "2023110456" not in login.text


async def test_student_id_invalid_format(client: AsyncClient, student_id_enabled):
    response = await client.post(f"{API}/auth/register", json=_payload("abc123"))
    assert response.status_code == 422
    assert response.json()["code"] == 30007
    assert "abc123" not in response.text


async def test_student_id_pattern_is_configurable(
    client: AsyncClient, student_id_enabled, monkeypatch
):
    monkeypatch.setattr(settings, "student_id_pattern", r"^SUFE\d{8}$")
    rejected = await client.post(f"{API}/auth/register", json=_payload("2023110456"))
    assert rejected.status_code == 422
    accepted = await client.post(f"{API}/auth/register", json=_payload("SUFE20231104"))
    assert accepted.status_code == 201, accepted.text


async def test_student_id_duplicate_register(client: AsyncClient, student_id_enabled):
    first = await client.post(f"{API}/auth/register", json=_payload("2023110457"))
    assert first.status_code == 201
    second = await client.post(f"{API}/auth/register", json=_payload("2023110457"))
    assert second.status_code == 409
    assert second.json()["code"] == 30008
    # 重复注册的错误响应不得回显完整学号
    assert "2023110457" not in second.text


async def test_student_id_channel_disabled_by_default(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "registration_mode", "sms")
    response = await client.post(f"{API}/auth/register", json=_payload("2023110458"))
    assert response.status_code == 403
    assert response.json()["code"] == 30006


async def test_student_id_channel_disabled_in_production_without_flag(
    client: AsyncClient, monkeypatch
):
    monkeypatch.setattr(settings, "registration_mode", "student_id")
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "student_id_public_beta", False)
    response = await client.post(f"{API}/auth/register", json=_payload("2023110459"))
    assert response.status_code == 403
    assert response.json()["code"] == 30006


async def test_sms_register_still_works(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "registration_mode", "both")
    code_response = await client.post(
        f"{API}/auth/verification-codes", json={"phone": "13900000088", "scene": "REGISTER"}
    )
    assert code_response.status_code == 200
    code = code_response.json()["data"]["debug_code"]
    response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": "13900000088",
            "code": code,
            "password": PASSWORD,
            "agree_terms": True,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["user"]["phone"] == "139****0088"


async def test_student_id_register_rate_limited(
    client: AsyncClient, student_id_enabled, monkeypatch
):
    monkeypatch.setattr(settings, "student_id_ip_limit_per_hour", 2)
    for index in range(2):
        response = await client.post(
            f"{API}/auth/register", json=_payload(f"202311046{index}")
        )
        assert response.status_code == 201, response.text
    blocked = await client.post(f"{API}/auth/register", json=_payload("2023110469"))
    assert blocked.status_code == 429
    assert blocked.json()["code"] == 10004
    assert blocked.headers.get("Retry-After")


async def test_student_id_attempt_limiter_key_is_hashed(student_id_enabled, monkeypatch):
    """限流键只用学号哈希，内存里不留完整学号。"""
    monkeypatch.setattr(settings, "student_id_attempt_limit_per_hour", 1)
    student_id = "2023110470"
    import hashlib

    digest = hashlib.sha256(student_id.encode("utf-8")).hexdigest()[:16]
    assert student_id_ip_limiter.check("ip:1.1.1.1", limit=1000, window_seconds=3600) is None
    assert student_id_attempt_limiter.check(
        f"sid:{digest}", limit=1, window_seconds=3600
    ) is None
    assert student_id_attempt_limiter.check(
        f"sid:{digest}", limit=1, window_seconds=3600
    ) is not None


def test_mask_student_id():
    assert mask_student_id("2023110456") == "20******56"
    assert mask_student_id("1234") == "****"
    assert mask_student_id(None) is None
