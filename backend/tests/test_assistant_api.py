"""站内 AI 助手接口测试：鉴权、BYOK 前置、多轮上下文、限额与失败语义。

全部使用假 provider，不访问网络；BYOK 配置的连通性探测被替换为空操作。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from ai.config import AISettings
from ai.demo_data import build_demo_source
from ai.pipeline import AIPipeline
from ai.providers import ProviderError
from ai.providers.fake import ScriptedChatModel
from app.core.config import settings
from app.models import AssistantMessage, AssistantSession, UserAIConfig
from app.services import ai_config as ai_config_service
from app.services import ai_generation

API = "/api/v1"
ASSISTANT = f"{API}/assistant/messages"
HISTORY = f"{API}/assistant/sessions/{{session_id}}/messages"


def _pipeline(model) -> AIPipeline:
    settings = AISettings(
        provider="none",
        precomputed_enabled=False,
        cache_ttl_seconds=0,
        max_concurrency=1,
        max_calls_per_user_day=1000,
        max_tokens_per_user_day=1_000_000,
    )
    return AIPipeline(source=build_demo_source(), settings=settings, model=model)


def _patch_pipeline(monkeypatch, pipeline) -> None:
    async def fake_create(db, user_id, *, settings_override=None):
        return pipeline, None

    monkeypatch.setattr(ai_generation, "create_pipeline", fake_create)


async def _configure_ai(client, me, monkeypatch) -> None:
    """通过真实接口保存 BYOK 配置，确保额度行存在。"""

    async def fake_probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_config_service, "_probe", fake_probe)
    response = await client.put(
        f"{API}/ai/config",
        json={"provider": "deepseek", "api_key": "sk-test-1234"},
        headers=me["headers"],
    )
    assert response.status_code == 200, response.text


async def _send(client, me, message: str, session_id: str | None = None):
    body: dict = {"message": message}
    if session_id is not None:
        body["session_id"] = session_id
    return await client.post(ASSISTANT, json=body, headers=me["headers"])


async def _count_sessions(session_factory) -> int:
    async with session_factory() as session:
        return int(
            await session.scalar(select(func.count()).select_from(AssistantSession)) or 0
        )


async def test_requires_login(client):
    response = await client.post(ASSISTANT, json={"message": "你好"})
    assert response.status_code == 401
    assert response.json()["code"] == 20001

    history = await client.get(HISTORY.format(session_id="any"))
    assert history.status_code == 401
    assert history.json()["code"] == 20001


async def test_without_ai_config_returns_explicit_error(
    client, user_factory, session_factory
):
    me = await user_factory(phone="13900000101")
    response = await _send(client, me, "你好")
    assert response.status_code == 409
    assert response.json()["code"] == 100006
    # 不做静默降级，也不留下空会话
    assert await _count_sessions(session_factory) == 0


async def test_single_turn_persists_and_reads_back(
    client, user_factory, session_factory, monkeypatch
):
    me = await user_factory(phone="13900000102")
    await _configure_ai(client, me, monkeypatch)
    model = ScriptedChatModel(responses=["建议先补充一段项目经历，再投递后端岗位。"])
    _patch_pipeline(monkeypatch, _pipeline(model))

    response = await _send(client, me, "我想投后端岗，简历要改什么？")
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["session_id"]
    assert data["user_message"]["role"] == "user"
    assert data["reply"]["role"] == "assistant"
    assert data["reply"]["content"] == "建议先补充一段项目经历，再投递后端岗位。"
    assert data["model"] == "fake:scripted"
    assert data["context"]["history_messages"] == 0
    assert data["usage"]["input_tokens_est"] > 0

    async with session_factory() as session:
        stored = await session.scalar(
            select(AssistantSession).where(
                AssistantSession.id == data["session_id"]
            )
        )
        messages = list(
            (
                await session.scalars(
                    select(AssistantMessage)
                    .where(AssistantMessage.session_id == data["session_id"])
                    .order_by(AssistantMessage.created_at)
                )
            ).all()
        )
        config = await session.scalar(
            select(UserAIConfig).where(UserAIConfig.user_id == me["id"])
        )

    assert stored is not None
    assert stored.message_count == 2
    assert [item.role for item in messages] == ["user", "assistant"]
    assert config is not None and config.daily_calls == 1

    history = await client.get(
        HISTORY.format(session_id=data["session_id"]), headers=me["headers"]
    )
    assert history.status_code == 200
    body = history.json()["data"]
    assert body["session"]["id"] == data["session_id"]
    assert [item["role"] for item in body["messages"]] == ["user", "assistant"]
    assert body["messages"][0]["content"] == "我想投后端岗，简历要改什么？"


async def test_multi_turn_carries_recent_context(
    client, user_factory, monkeypatch
):
    me = await user_factory(phone="13900000103")
    await _configure_ai(client, me, monkeypatch)
    model = ScriptedChatModel(responses=["第一轮回复", "第二轮回复"])
    _patch_pipeline(monkeypatch, _pipeline(model))

    first = await _send(client, me, "我想投后端岗")
    assert first.status_code == 200, first.text
    session_id = first.json()["data"]["session_id"]

    second = await _send(client, me, "那技能呢？", session_id=session_id)
    assert second.status_code == 200, second.text
    data = second.json()["data"]
    assert data["session_id"] == session_id
    assert data["context"]["history_messages"] == 2

    prompt = model.calls[-1]
    assert "我想投后端岗" in prompt
    # 最新一轮用户输入排在历史之后
    assert prompt.splitlines()[-1] == "那技能呢？"


async def test_rejects_overlong_message(client, user_factory, session_factory):
    me = await user_factory(phone="13900000104")

    response = await _send(client, me, "求" * 2001)
    assert response.status_code == 422
    assert response.json()["code"] == 100007

    too_big = await _send(client, me, "求" * 5001)
    assert too_big.status_code == 422
    assert too_big.json()["code"] == 10001

    assert await _count_sessions(session_factory) == 0


async def test_daily_quota_exceeded(client, user_factory, session_factory, monkeypatch):
    me = await user_factory(phone="13900000105")
    await _configure_ai(client, me, monkeypatch)
    model = ScriptedChatModel(responses=["不应被调用"])
    _patch_pipeline(monkeypatch, _pipeline(model))

    async with session_factory() as session:
        await session.execute(
            update(UserAIConfig)
            .where(UserAIConfig.user_id == me["id"])
            .values(
                daily_date=datetime.now(UTC).date(),
                daily_calls=settings.ai_daily_call_limit,
                daily_tokens=0,
            )
        )
        await session.commit()

    response = await _send(client, me, "你好")
    assert response.status_code == 429
    assert response.json()["code"] == 60005
    assert model.call_count == 0
    assert await _count_sessions(session_factory) == 0


class _FailingPipeline:
    """模拟上游失败：直接抛出指定类型的 ProviderError。"""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.call_count = 0

    def chat(self, **_kwargs):
        self.call_count += 1
        raise ProviderError(self.kind)


async def test_upstream_timeout_returns_100003_without_persisting(
    client, user_factory, session_factory, monkeypatch
):
    me = await user_factory(phone="13900000106")
    await _configure_ai(client, me, monkeypatch)
    pipeline = _FailingPipeline("timeout")
    _patch_pipeline(monkeypatch, pipeline)

    response = await _send(client, me, "你好")
    assert response.status_code == 504
    assert response.json()["code"] == 100003
    assert "data" in response.json() and response.json()["data"] is None
    assert pipeline.call_count == 1
    assert await _count_sessions(session_factory) == 0

    async with session_factory() as session:
        config = await session.scalar(
            select(UserAIConfig).where(UserAIConfig.user_id == me["id"])
        )
    # 失败轮次不扣次数
    assert config is not None and config.daily_calls == 0


async def test_upstream_bad_response_returns_100002(
    client, user_factory, monkeypatch
):
    me = await user_factory(phone="13900000107")
    await _configure_ai(client, me, monkeypatch)
    _patch_pipeline(monkeypatch, _FailingPipeline("bad_response"))

    response = await _send(client, me, "你好")
    assert response.status_code == 502
    assert response.json()["code"] == 100002


async def test_history_trimmed_to_last_ten_rounds(
    client, user_factory, session_factory, monkeypatch
):
    me = await user_factory(phone="13900000108")
    await _configure_ai(client, me, monkeypatch)
    model = ScriptedChatModel(responses=["当前回复"])
    _patch_pipeline(monkeypatch, _pipeline(model))

    session_id = "sess-trim-001"
    base = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=30)
    async with session_factory() as session:
        session.add(
            AssistantSession(
                id=session_id,
                user_id=me["id"],
                title="历史裁剪",
                message_count=24,
            )
        )
        for index in range(1, 13):
            session.add(
                AssistantMessage(
                    id=f"u-{index:02d}",
                    session_id=session_id,
                    role="user",
                    content=f"第{index}轮问题",
                    created_at=base + timedelta(minutes=2 * index),
                )
            )
            session.add(
                AssistantMessage(
                    id=f"a-{index:02d}",
                    session_id=session_id,
                    role="assistant",
                    content=f"第{index}轮回答",
                    created_at=base + timedelta(minutes=2 * index, seconds=30),
                )
            )
        await session.commit()

    response = await _send(client, me, "继续", session_id=session_id)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["context"]["history_messages"] == 20

    prompt = model.calls[-1]
    assert "第12轮问题" in prompt
    assert "第3轮问题" in prompt
    assert "第2轮问题" not in prompt
    assert "第1轮问题" not in prompt


async def test_blocked_input_is_rejected(client, user_factory):
    me = await user_factory(phone="13900000109")
    response = await _send(client, me, "可以帮我代写论文吗")
    assert response.status_code == 422
    assert response.json()["code"] == 80003


async def test_pii_masked_before_prompt(client, user_factory, monkeypatch):
    me = await user_factory(phone="13900000110")
    await _configure_ai(client, me, monkeypatch)
    model = ScriptedChatModel(responses=["已收到"])
    _patch_pipeline(monkeypatch, _pipeline(model))

    response = await _send(client, me, "我的手机号是 13800138000，帮我记一下")
    assert response.status_code == 200, response.text

    prompt = model.calls[-1]
    assert "13800138000" not in prompt
    assert "138****8000" in prompt
