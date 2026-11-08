"""测试夹具：独立的内存 SQLite、依赖覆盖与限流重置。"""

# ruff: noqa: E402  环境变量必须先于 app 导入注入

from __future__ import annotations

import os

# 配置改为 fail-closed 后，测试进程必须在导入 app 之前注入环境变量
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET", "test-only-secret-0123456789abcdef0123")
os.environ.setdefault("SMS_DEBUG_MODE", "true")
# 避免本地 backend/.env（如 REGISTRATION_MODE=student_id）影响单测注册流程；
# 需要验证特定注册模式的用例会在用例内显式 monkeypatch。
os.environ.setdefault("REGISTRATION_MODE", "both")
os.environ.setdefault("BETA_INVITE_CODES", "test-invite-2026,test-invite-backup")
os.environ.setdefault("CORS_ALLOW_ORIGINS", "http://localhost:5173")
# BYOK 测试密钥：只在测试进程注入，真实环境必须由部署方设置
os.environ.setdefault("AI_CONFIG_ENCRYPTION_KEY", "test-only-ai-config-key")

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
    monkeypatch.setattr(settings, "student_id_ip_limit_per_hour", 1000)
    monkeypatch.setattr(settings, "student_id_attempt_limit_per_hour", 1000)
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
async def client(session_factory, monkeypatch):
    from app.db import session as db_session

    # 后台任务（简历异步编译）使用独立会话；测试同样指向内存库
    monkeypatch.setattr(db_session, "SessionLocal", session_factory)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def user_factory(client):
    """注册并通过 API 拿到 Bearer 头；测试只需关心业务，不重复登录流程。"""
    from tests.helpers import register_user

    async def _create(phone: str = "13900000001", nickname: str = "测试用户"):
        return await register_user(client, phone=phone, nickname=nickname)

    return _create


@pytest_asyncio.fixture
async def market(session_factory):
    """最小岗位市场数据：字典 + 企业 + 岗位 + 技能/专业关系。"""
    from tests.helpers import seed_market

    async with session_factory() as session:
        data = await seed_market(session)
        await session.commit()
    return data
