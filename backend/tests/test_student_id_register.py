"""公测学号直注通道：成功 / 格式非法 / 重复 / 开关关闭 / 短信通道仍可用 / 脱敏与限流。"""

from __future__ import annotations

import asyncio

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.rate_limit import student_id_attempt_limiter, student_id_ip_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.services.auth import normalise_student_id
from app.utils.masking import mask_student_id
from tests.helpers import API, INVITE_CODE, PASSWORD


def _payload(student_id: str, **overrides) -> dict:
    body = {
        "method": "student_id",
        "student_id": student_id,
        "password": PASSWORD,
        "nickname": "上财同学",
        "invite_code": INVITE_CODE,
        "agree_terms": True,
    }
    body.update(overrides)
    return body


@pytest.fixture
def student_id_enabled(monkeypatch):
    monkeypatch.setattr(settings, "registration_mode", "both")
    monkeypatch.setattr(settings, "student_id_public_beta", True)


@pytest_asyncio.fixture
async def concurrent_client(tmp_path, monkeypatch):
    """文件库 + 独立连接，真实复现两个请求同时写同一学号。"""
    from app.db import session as db_session

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'concurrent.db'}",
        connect_args={"timeout": 30},
    )
    async with engine.begin() as conn:
        await conn.exec_driver_sql("PRAGMA journal_mode=WAL")
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_session, "SessionLocal", factory)

    async def override_get_db():
        async with factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()
    await engine.dispose()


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


@pytest.mark.parametrize(
    "student_id",
    [
        "202511119",  # 9 位
        "20251111911",  # 11 位
        "2017123456",  # 年份早于 2018
        "2036123456",  # 年份晚于 2035
        "2025ABCDEF",  # 含字母
        "２０２５１１１１１１",  # 全角数字：\d 会放过，[0-9] 不会
        "abc123",
    ],
)
async def test_student_id_invalid_format(
    client: AsyncClient, student_id_enabled, student_id
):
    response = await client.post(f"{API}/auth/register", json=_payload(student_id))
    assert response.status_code == 422
    assert response.json()["code"] == 30007
    assert student_id not in response.text


@pytest.mark.parametrize(
    "student_id",
    [
        "2025111191",  # 甲方给定示例
        "2018000001",  # 年份下边界
        "2035999999",  # 年份上边界
        "2026123456",  # 既有演示学号
        "2026110502",  # 既有演示学号
    ],
)
def test_student_id_default_pattern_accepts_existing_ids(student_id):
    assert normalise_student_id(student_id, "SUFE") == student_id


async def test_users_student_id_has_database_unique_index(engine):
    """唯一性必须由数据库约束兜底，不能只靠应用层查重。"""
    async with engine.connect() as conn:
        indexes = (await conn.exec_driver_sql("PRAGMA index_list('users')")).fetchall()
        unique_names = [row[1] for row in indexes if row[2] == 1]
        assert unique_names
        columns = []
        for name in unique_names:
            info = (
                await conn.exec_driver_sql(f"PRAGMA index_info('{name}')")
            ).fetchall()
            columns.append(tuple(row[2] for row in info))
    assert ("student_id",) in columns


async def test_student_id_pattern_is_configurable(
    client: AsyncClient, student_id_enabled, monkeypatch
):
    # 学号规则按学校配置；这里覆写 SUFE 的规则验证配置生效
    monkeypatch.setattr(
        settings,
        "school_student_id_patterns",
        '{"SUFE": "^SUFE\\\\d{8}$", '
        '"BUPT": "^20(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$", '
        '"WHUT": "^10(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$"}',
    )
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


async def test_student_id_concurrent_register_only_one_succeeds(
    concurrent_client: AsyncClient, student_id_enabled
):
    payload = _payload("2025111199")
    responses = await asyncio.gather(
        concurrent_client.post(f"{API}/auth/register", json=payload),
        concurrent_client.post(f"{API}/auth/register", json=payload),
    )

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [201, 409], [response.text for response in responses]
    conflict = next(response for response in responses if response.status_code == 409)
    assert conflict.json()["code"] == 30008
    assert "2025111199" not in conflict.text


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
            "invite_code": INVITE_CODE,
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
