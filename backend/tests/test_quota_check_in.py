"""每日签到领额度：窗口内外、幂等、封顶、并发与未登录。

签到规则：免费窗口结束后每天 1 次、每次最多 3 次、总额度封顶 20；
日期以 Asia/Shanghai 自然日为准；同一天重复签到幂等且不重复加额度。
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.db.session as db_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.models import QuotaCheckIn, User
from app.services import quota as quota_service
from app.utils.context import utcnow
from tests.helpers import register_user

API = "/api/v1"
CHECK_IN_URL = f"{API}/users/me/quota/check-in"


@pytest_asyncio.fixture
async def concurrent_client(tmp_path, monkeypatch):
    """文件型 SQLite + 独立连接，模拟真实并发签到。

    conftest 的内存库使用 StaticPool 单连接，无法验证跨连接的唯一约束竞争，
    因此这里单独起一个文件库，并开启 WAL + busy timeout 让写请求排队等待。
    """
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'check-in-concurrency.db'}",
        connect_args={"timeout": 30},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("PRAGMA journal_mode=WAL"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_session, "SessionLocal", factory)

    async def override_get_db():
        async with factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, factory
    fastapi_app.dependency_overrides.clear()
    await engine.dispose()


async def _make_expired_user(session_factory, user_factory, phone: str) -> dict:
    """注册后把 created_at 调到 14 天免费窗口之外。"""
    me = await user_factory(phone=phone)
    async with session_factory() as db:
        user = await db.get(User, me["id"])
        assert user is not None
        user.created_at = utcnow() - timedelta(days=30)
        await db.commit()
    return me


async def _set_quota(session_factory, user_id: str, quota_remaining: int) -> None:
    async with session_factory() as db:
        user = await db.get(User, user_id)
        assert user is not None
        user.quota_remaining = quota_remaining
        await db.commit()


async def _check_in_count(session_factory, user_id: str) -> int:
    async with session_factory() as db:
        return (
            await db.scalar(
                select(func.count())
                .select_from(QuotaCheckIn)
                .where(QuotaCheckIn.user_id == user_id)
            )
        ) or 0


def test_shanghai_today_uses_utc_plus_8():
    # UTC 16:30 已跨到上海次日
    moment = datetime(2026, 11, 8, 16, 30, tzinfo=UTC)
    assert quota_service.shanghai_today(moment) == date(2026, 11, 9)

    # UTC 15:59 仍是上海当天
    moment = datetime(2026, 11, 8, 15, 59, tzinfo=UTC)
    assert quota_service.shanghai_today(moment) == date(2026, 11, 8)


async def test_check_in_rejected_inside_free_window(
    client: AsyncClient, user_factory, session_factory
):
    me = await user_factory(phone="13900000090")

    response = await client.post(CHECK_IN_URL, headers=me["headers"])

    assert response.status_code == 409, response.text
    assert response.json()["code"] == 30015
    assert "免费期" in response.json()["message"]
    assert await _check_in_count(session_factory, me["id"]) == 0


async def test_first_check_in_outside_window_grants_three(
    client: AsyncClient, user_factory, session_factory
):
    me = await _make_expired_user(session_factory, user_factory, "13900000091")

    before = await client.get(f"{API}/users/me", headers=me["headers"])
    assert before.status_code == 200, before.text
    assert before.json()["data"]["user"]["checked_in_today"] is False

    response = await client.post(CHECK_IN_URL, headers=me["headers"])

    assert response.status_code == 200, response.text
    check = response.json()["data"]["check_in"]
    assert check["already_checked_in"] is False
    assert check["granted"] == 3
    assert check["quota_before"] == 10
    assert check["quota_remaining"] == 13
    assert check["quota_cap"] == 20
    assert check["capped"] is False
    assert check["check_in_date"] == quota_service.shanghai_today().isoformat()
    assert await _check_in_count(session_factory, me["id"]) == 1

    quota = await client.get(f"{API}/users/me/quota", headers=me["headers"])
    assert quota.json()["data"]["quota"]["quota_remaining"] == 13
    assert quota.json()["data"]["quota"]["checked_in_today"] is True

    after = await client.get(f"{API}/users/me", headers=me["headers"])
    assert after.status_code == 200, after.text
    assert after.json()["data"]["user"]["checked_in_today"] is True


async def test_same_day_repeat_is_idempotent(
    client: AsyncClient, user_factory, session_factory
):
    me = await _make_expired_user(session_factory, user_factory, "13900000092")

    first = await client.post(CHECK_IN_URL, headers=me["headers"])
    second = await client.post(CHECK_IN_URL, headers=me["headers"])

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    first_check = first.json()["data"]["check_in"]
    second_check = second.json()["data"]["check_in"]
    assert first_check["already_checked_in"] is False
    assert second_check["already_checked_in"] is True
    assert second_check["check_in_id"] == first_check["check_in_id"]
    assert second_check["granted"] == 0
    assert second_check["quota_remaining"] == 13
    assert await _check_in_count(session_factory, me["id"]) == 1


@pytest.mark.parametrize(
    ("quota_before", "expected_grant", "expected_after"),
    [
        (18, 2, 20),
        (19, 1, 20),
        (20, 0, 20),
    ],
)
async def test_check_in_respects_cap(
    client: AsyncClient,
    user_factory,
    session_factory,
    quota_before: int,
    expected_grant: int,
    expected_after: int,
):
    me = await _make_expired_user(session_factory, user_factory, "13900000093")
    await _set_quota(session_factory, me["id"], quota_before)

    response = await client.post(CHECK_IN_URL, headers=me["headers"])

    assert response.status_code == 200, response.text
    check = response.json()["data"]["check_in"]
    assert check["granted"] == expected_grant
    assert check["quota_before"] == quota_before
    assert check["quota_remaining"] == expected_after
    assert check["capped"] is True

    # 封顶后同一天重复签到仍幂等，不再加额度
    repeat = await client.post(CHECK_IN_URL, headers=me["headers"])
    assert repeat.status_code == 200
    assert repeat.json()["data"]["check_in"]["already_checked_in"] is True
    assert repeat.json()["data"]["check_in"]["granted"] == 0
    assert repeat.json()["data"]["check_in"]["quota_remaining"] == expected_after


async def test_concurrent_check_in_only_grants_once(concurrent_client):
    client, factory = concurrent_client
    me = await register_user(client, phone="13900000094")
    async with factory() as db:
        user = await db.get(User, me["id"])
        assert user is not None
        user.created_at = utcnow() - timedelta(days=30)
        await db.commit()

    responses = await asyncio.gather(
        client.post(CHECK_IN_URL, headers=me["headers"]),
        client.post(CHECK_IN_URL, headers=me["headers"]),
    )

    assert all(resp.status_code == 200 for resp in responses), [
        resp.text for resp in responses
    ]
    checks = [resp.json()["data"]["check_in"] for resp in responses]
    first_checks = [item for item in checks if item["already_checked_in"] is False]
    repeats = [item for item in checks if item["already_checked_in"] is True]
    assert len(first_checks) == 1 and len(repeats) == 1
    assert first_checks[0]["granted"] == 3
    assert repeats[0]["granted"] == 0
    assert all(item["quota_remaining"] == 13 for item in checks)
    assert await _check_in_count(factory, me["id"]) == 1


async def test_check_in_requires_login(client: AsyncClient):
    response = await client.post(CHECK_IN_URL)

    assert response.status_code == 401, response.text
    assert response.json()["code"] == 20001
