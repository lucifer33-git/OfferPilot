"""测试夹具：独立的内存 SQLite、依赖覆盖与限流重置。"""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  注册模型到 Base.metadata
from app.core.config import settings
from app.core.rate_limit import reset_all_limiters
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app


@pytest.fixture(autouse=True)
def relaxed_limits(monkeypatch):
    """单测默认放宽 IP 限额，避免用例间相互影响；限流本身另有用例覆盖。"""
    monkeypatch.setattr(settings, "register_ip_limit_per_hour", 1000)
    monkeypatch.setattr(settings, "login_ip_limit_per_minute", 1000)
    monkeypatch.setattr(settings, "verification_ip_limit_per_hour", 1000)
    reset_all_limiters()
    yield
    reset_all_limiters()


@pytest_asyncio.fixture
async def engine():
    test_engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    await test_engine.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()
