"""平台级 AI 算力配置测试：权限、加密不回显、优先级、停用熔断、预算与用量。"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import delete, select, update

from app.core.config import settings
from app.core.errors import ApiError
from app.core.ssrf import PinnedTarget
from app.models import PlatformAIConfig, PlatformAIConfigAudit, PlatformAIUsage, User
from app.services import ai_config as ai_config_service
from app.services import platform_ai

API = "/api/v1"
PLATFORM = f"{API}/admin/ai/platform"


async def _set_role(session_factory, user_id: str, role: str = "SUPER_ADMIN") -> None:
    async with session_factory() as session:
        await session.execute(update(User).where(User.id == user_id).values(role=role))
        await session.commit()


async def _save_platform(client, headers, **overrides) -> dict:
    body = {
        "provider": "deepseek",
        "api_key": "sk-platform-secret-9876",
        "status": "ACTIVE",
    }
    body.update(overrides)
    response = await client.put(PLATFORM, json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _resolve(session_factory, user_id: str) -> dict | None:
    async with session_factory() as session:
        return await ai_config_service.resolve_runtime_config(session, user_id)


@pytest.mark.asyncio
async def test_permissions_only_super_admin(client, user_factory, session_factory):
    normal = await user_factory(phone="13900000201")
    response = await client.get(PLATFORM, headers=normal["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 20008

    school_admin = await user_factory(phone="13900000202")
    await _set_role(session_factory, school_admin["id"], "SCHOOL_ADMIN")
    response = await client.get(PLATFORM, headers=school_admin["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 20008

    super_admin = await user_factory(phone="13900000203")
    await _set_role(session_factory, super_admin["id"])
    response = await client.get(PLATFORM, headers=super_admin["headers"])
    assert response.status_code == 200
    assert response.json()["data"]["configured"] is False


@pytest.mark.asyncio
async def test_save_encrypts_and_never_echoes_key(client, user_factory, session_factory):
    admin = await user_factory(phone="13900000211")
    await _set_role(session_factory, admin["id"])

    response = await client.put(
        PLATFORM,
        json={"provider": "deepseek", "api_key": "sk-platform-secret-9876"},
        headers=admin["headers"],
    )
    assert response.status_code == 200, response.text
    assert "sk-platform-secret-9876" not in response.text
    data = response.json()["data"]
    assert data["key_hint"] == "9876"
    assert data["has_key"] is True
    assert data["status"] == "ACTIVE"

    async with session_factory() as session:
        row = await session.scalar(select(PlatformAIConfig))
        assert row is not None
        assert row.api_key_cipher and "sk-platform-secret-9876" not in row.api_key_cipher
        audits = list(await session.scalars(select(PlatformAIConfigAudit)))
        assert audits and "api_key" in audits[-1].changed_fields
        assert "sk-platform-secret-9876" not in audits[-1].changed_fields

    # 只改模型名时保留原密钥，不产生新的密文覆盖
    updated = await _save_platform(
        client, admin["headers"], api_key=None, model_name="deepseek-reasoner"
    )
    assert updated["key_hint"] == "9876"
    assert updated["model_name"] == "deepseek-reasoner"
    assert "sk-platform-secret-9876" not in str(updated)


@pytest.mark.asyncio
async def test_rejects_host_outside_whitelist(client, user_factory, session_factory):
    admin = await user_factory(phone="13900000221")
    await _set_role(session_factory, admin["id"])

    response = await client.put(
        PLATFORM,
        json={
            "provider": "openai-compatible",
            "base_url": "https://evil.example.com/v1",
            "model_name": "gpt-4o-mini",
            "api_key": "sk-test-0001",
        },
        headers=admin["headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == 60008


@pytest.mark.asyncio
async def test_disabled_platform_is_treated_as_unconfigured(
    client, user_factory, session_factory
):
    admin = await user_factory(phone="13900000231")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])

    user = await user_factory(phone="13900000232")
    assert (await _resolve(session_factory, user["id"]))["source"] == "platform"

    response = await client.put(
        PLATFORM, json={"status": "DISABLED"}, headers=admin["headers"]
    )
    assert response.status_code == 200, response.text
    assert await _resolve(session_factory, user["id"]) is None

    # 未配置可用模型时，助手接口仍然返回既有的 100006
    chat = await client.post(
        f"{API}/assistant/messages", json={"message": "你好"}, headers=user["headers"]
    )
    assert chat.status_code == 409
    assert chat.json()["code"] == 100006


@pytest.mark.asyncio
async def test_user_key_takes_priority_over_platform(
    client, user_factory, session_factory, monkeypatch
):
    admin = await user_factory(phone="13900000241")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])

    async def fake_probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_config_service, "_probe", fake_probe)

    user = await user_factory(phone="13900000242")
    response = await client.put(
        f"{API}/ai/config",
        json={"provider": "deepseek", "api_key": "sk-user-key-4321"},
        headers=user["headers"],
    )
    assert response.status_code == 200, response.text

    runtime = await _resolve(session_factory, user["id"])
    assert runtime is not None
    assert runtime["source"] == "user"
    assert runtime["api_key"] == "sk-user-key-4321"

    # 用户自带 key 时用量记在用户配置上，不写入平台账本
    async with session_factory() as session:
        await ai_config_service.consume_ai_usage(session, user["id"], 10)
        await session.commit()
        assert await session.scalar(select(PlatformAIUsage)) is None


@pytest.mark.asyncio
async def test_platform_usage_accounting_and_summary(
    client, user_factory, session_factory
):
    admin = await user_factory(phone="13900000251")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])

    user = await user_factory(phone="13900000252")
    async with session_factory() as session:
        await session.execute(
            update(User).where(User.id == user["id"]).values(student_id="20251234")
        )
        await session.commit()

    await platform_ai.reserve_call(user["id"])
    async with session_factory() as session:
        await ai_config_service.consume_ai_usage(session, user["id"], 30)
        await session.commit()

    response = await client.get(f"{PLATFORM}/usage", headers=admin["headers"])
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["global"]["call_count"] == 1
    assert data["global"]["token_count"] == 30
    assert data["today"]["call_count"] == 1
    assert data["top_users"][0]["user_id"] == user["id"]
    # 学号按 PII 约定脱敏输出
    assert data["top_users"][0]["student_id"] == "20****34"


@pytest.mark.asyncio
async def test_daily_budget_fails_fast_before_upstream(
    client, user_factory, session_factory, monkeypatch
):
    admin = await user_factory(phone="13900000261")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])

    user = await user_factory(phone="13900000262")
    # 先清空当日用量，避免同库其它用例的计数影响 1 次预算的判断
    async with session_factory() as session:
        await session.execute(delete(PlatformAIUsage))
        await session.commit()
    monkeypatch.setattr(settings, "platform_ai_daily_call_limit", 1)

    await platform_ai.reserve_call(user["id"])

    response = await client.post(
        f"{API}/assistant/messages", json={"message": "你好"}, headers=user["headers"]
    )
    assert response.status_code == 429
    assert response.json()["code"] == 60009

    with pytest.raises(ApiError) as excinfo:
        async with session_factory() as session:
            await platform_ai.ensure_budget(session)
    assert excinfo.value.code == 60009


@pytest.mark.asyncio
async def test_rejects_provider_switch_without_new_key(client, user_factory, session_factory):
    """换服务商但不填新 key：拒绝保存，避免旧厂商密钥发往新地址。"""
    admin = await user_factory(phone="13900000281")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])

    response = await client.put(
        PLATFORM, json={"provider": "dashscope"}, headers=admin["headers"]
    )
    assert response.status_code == 422
    assert response.json()["code"] == 60001

    # 补上新 key 后允许切换
    switched = await _save_platform(
        client, admin["headers"], provider="dashscope", api_key="sk-dashscope-5678"
    )
    assert switched["provider"] == "dashscope"
    assert switched["key_hint"] == "5678"


@pytest.mark.asyncio
async def test_short_key_does_not_echo_plaintext(client, user_factory, session_factory):
    """长度 ≤ 8 的 key 不生成后四位提示，避免等同于回显明文。"""
    admin = await user_factory(phone="13900000282")
    await _set_role(session_factory, admin["id"])

    data = await _save_platform(client, admin["headers"], api_key="abcd1234")
    assert data["has_key"] is True
    assert data["key_hint"] == ""
    assert "abcd1234" not in str(data)


@pytest.mark.asyncio
async def test_user_daily_call_limit_rejects_second_reserve(
    client, user_factory, session_factory, monkeypatch
):
    """条件更新保证同一用户不会越过日调用上限（并发也只会有一个成功）。"""
    admin = await user_factory(phone="13900000283")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])
    user = await user_factory(phone="13900000284")
    monkeypatch.setattr(settings, "ai_daily_call_limit", 1)

    await platform_ai.reserve_call(user["id"])

    with pytest.raises(ApiError) as excinfo:
        await platform_ai.reserve_call(user["id"])
    assert excinfo.value.code == 60005


@pytest.mark.asyncio
async def test_reserve_call_commits_in_its_own_transaction(
    client, user_factory, session_factory
):
    """预占走独立短事务并立即提交：调用方回滚也不会丢掉这次计数。"""
    user = await user_factory(phone="13900000285")

    await platform_ai.reserve_call(user["id"])

    async with session_factory() as session:
        row = await session.scalar(
            select(PlatformAIUsage).where(PlatformAIUsage.user_id == user["id"])
        )
        assert row is not None
        assert row.call_count == 1


@pytest.mark.asyncio
async def test_assistant_usage_limit_maps_to_60005(
    client, user_factory, session_factory, monkeypatch
):
    """个人日额度用尽应返回 60005，而不是被误报成「AI 配置不可用」。"""
    admin = await user_factory(phone="13900000286")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])
    user = await user_factory(phone="13900000287")
    monkeypatch.setattr(settings, "ai_daily_call_limit", 1)
    await platform_ai.reserve_call(user["id"])

    response = await client.post(
        f"{API}/assistant/messages", json={"message": "你好"}, headers=user["headers"]
    )
    assert response.status_code == 429
    assert response.json()["code"] == 60005


@pytest.mark.asyncio
async def test_probe_reports_status_without_leaking_secret(
    client, user_factory, session_factory, monkeypatch
):
    admin = await user_factory(phone="13900000271")
    await _set_role(session_factory, admin["id"])
    await _save_platform(client, admin["headers"])

    async def fake_resolve(url: str, **_kwargs) -> PinnedTarget:
        return PinnedTarget(
            url=url, scheme="https", host="api.deepseek.com", port=443, ip="1.1.1.1"
        )

    async def fake_probe_target(*_args, **_kwargs) -> int:
        return 200

    monkeypatch.setattr(platform_ai, "resolve_public_target", fake_resolve)
    monkeypatch.setattr(platform_ai, "_probe_target", fake_probe_target)

    response = await client.post(f"{PLATFORM}/test", headers=admin["headers"])
    assert response.status_code == 200, response.text
    assert "sk-platform-secret-9876" not in response.text
    data = response.json()["data"]
    assert data["ok"] is True
    assert data["upstream_status"] == 200
    assert data["latency_ms"] >= 0

    async def failing_probe(*_args, **_kwargs) -> int:
        raise httpx.ConnectError("boom")

    monkeypatch.setattr(platform_ai, "_probe_target", failing_probe)
    response = await client.post(f"{PLATFORM}/test", headers=admin["headers"])
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["ok"] is False
    assert data["upstream_status"] is None
    assert data["error_kind"] == "network"
