"""BYOK 接口：保存/读取/删除、密钥不回传、用户隔离、缺少加密密钥降级。"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.errors import ApiError
from app.core.ssrf import PinnedTarget
from app.models import UserAIConfig
from app.services import ai_config as ai_service

API = "/api/v1/ai/config"


async def test_ai_config_requires_auth(client):
    response = await client.get(API)
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_ai_config_unavailable_without_encryption_key(
    client, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "ai_config_encryption_key", "")
    me = await user_factory(phone="13900000070")
    response = await client.get(API, headers=me["headers"])
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["available"] is False
    assert data["configured"] is False

    put = await client.put(
        API,
        json={"provider": "deepseek", "api_key": "sk-test-1234"},
        headers=me["headers"],
    )
    assert put.status_code == 503
    assert put.json()["code"] == 60006


async def test_save_read_delete_never_returns_plaintext(
    client, user_factory, session_factory, monkeypatch
):
    async def fake_probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_service, "_probe", fake_probe)
    me = await user_factory(phone="13900000071")

    put = await client.put(
        API,
        json={"provider": "deepseek", "api_key": "sk-test-abcd"},
        headers=me["headers"],
    )
    assert put.status_code == 200, put.text
    payload = put.json()["data"]
    assert payload["configured"] is True
    assert payload["key_hint"] == "abcd"
    assert "api_key" not in payload
    assert "sk-test-abcd" not in put.text

    fetched = await client.get(API, headers=me["headers"])
    assert fetched.status_code == 200
    assert fetched.json()["data"]["model_name"] == "deepseek-chat"
    assert "sk-test-abcd" not in fetched.text

    async with session_factory() as session:
        row = await session.scalar(
            select(UserAIConfig).where(UserAIConfig.user_id == me["id"])
        )
        assert row is not None
        assert row.api_key_cipher != "sk-test-abcd"
        assert "sk-test-abcd" not in (row.api_key_cipher or "")

    deleted = await client.delete(API, headers=me["headers"])
    assert deleted.status_code == 200
    after = await client.get(API, headers=me["headers"])
    assert after.json()["data"]["configured"] is False


async def test_user_isolation(client, user_factory, monkeypatch):
    async def fake_probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_service, "_probe", fake_probe)
    alice = await user_factory(phone="13900000072")
    bob = await user_factory(phone="13900000073")

    await client.put(
        API,
        json={"provider": "deepseek", "api_key": "sk-alice-9999"},
        headers=alice["headers"],
    )
    bob_config = await client.get(API, headers=bob["headers"])
    assert bob_config.status_code == 200
    assert bob_config.json()["data"]["configured"] is False


async def test_test_endpoint_with_one_time_key(client, user_factory, monkeypatch):
    async def fake_probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_service, "_probe", fake_probe)
    me = await user_factory(phone="13900000074")
    response = await client.post(
        f"{API}/test",
        json={"provider": "ollama", "base_url": "https://ollama.example.com/v1"},
        headers=me["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["ok"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "base_url",
    [
        "https://127.0.0.1:8000/v1",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/v1",
        "https://192.168.1.1/v1",
        "file:///etc/passwd",
    ],
)
async def test_rejects_internal_base_url(client, user_factory, base_url):
    me = await user_factory(phone="13900000076")
    response = await client.put(
        API,
        json={
            "provider": "openai-compatible",
            "base_url": base_url,
            "model_name": "my-model",
            "api_key": "sk-test-1234",
        },
        headers=me["headers"],
    )
    assert response.status_code == 422
    payload = response.json()
    assert payload["code"] == 60008
    assert payload["message"] == "该地址不被允许"


async def test_deepseek_requires_api_key(client, user_factory, monkeypatch):
    async def fake_probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_service, "_probe", fake_probe)
    me = await user_factory(phone="13900000075")
    response = await client.put(
        API, json={"provider": "deepseek"}, headers=me["headers"]
    )
    assert response.status_code == 422
    assert response.json()["code"] == 60001


class _FakeResponse:
    def __init__(self, status_code: int, body: dict | None = None):
        self.status_code = status_code
        self._body = body or {}

    def json(self) -> dict:
        return self._body


class _FakeClient:
    def __init__(self, outcome):
        self.outcome = outcome

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def post(self, *_args, **_kwargs):
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


async def _probe_with(monkeypatch, outcome):
    async def fake_target(*_args, **_kwargs):
        return PinnedTarget(
            url="https://api.deepseek.com/v1/chat/completions",
            scheme="https",
            host="api.deepseek.com",
            port=443,
            ip="8.8.8.8",
        )

    monkeypatch.setattr(ai_service, "resolve_public_target", fake_target)
    monkeypatch.setattr(ai_service.httpx, "AsyncClient", lambda **_kw: _FakeClient(outcome))
    await ai_service._probe(
        "deepseek", "https://api.deepseek.com/v1", "deepseek-chat", "sk-bad"
    )


async def test_probe_classifies_auth_error(monkeypatch):
    with pytest.raises(ApiError) as exc:
        await _probe_with(monkeypatch, _FakeResponse(401))
    assert exc.value.code == 60003


async def test_probe_classifies_missing_model(monkeypatch):
    body = {"error": {"code": "model_not_found", "message": "model does not exist"}}
    with pytest.raises(ApiError) as exc:
        await _probe_with(monkeypatch, _FakeResponse(404, body))
    assert exc.value.code == 60004

    with pytest.raises(ApiError) as exc:
        await _probe_with(monkeypatch, _FakeResponse(400, body))
    assert exc.value.code == 60004


async def test_probe_classifies_network_error(monkeypatch):
    with pytest.raises(ApiError) as exc:
        await _probe_with(monkeypatch, httpx.ConnectError("network down"))
    assert exc.value.code == 60002


async def test_probe_does_not_echo_upstream_body(monkeypatch):
    body = {"error": {"code": "invalid_request", "message": "secret body"}}
    with pytest.raises(ApiError) as exc:
        await _probe_with(monkeypatch, _FakeResponse(400, body))
    assert "secret body" not in exc.value.message
