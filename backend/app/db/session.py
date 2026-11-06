"""异步数据库会话与建表。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.base import Base

engine = create_async_engine(
    settings.database_url,
    echo=settings.db_echo,
    pool_pre_ping=True,
)


if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        """SQLite 连接级约束：WAL 提升读写并发，busy_timeout 避免瞬时锁冲突。

        公测单进程部署下，健康检查、后台任务与请求可能同时写库；没有 busy_timeout
        时 SQLite 会直接抛 `database is locked`。
        """
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"PRAGMA busy_timeout={settings.sqlite_busy_timeout_ms}")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

SessionLocal = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """独立会话：供 BackgroundTasks / 后台 worker 使用（不依赖请求生命周期）。

    测试通过 monkeypatch `SessionLocal` 指向内存库即可复用同一入口。
    """
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """MVP 阶段直接建表；进入多人协作前改用 Alembic 迁移。"""
    import app.models  # noqa: F401  确保模型注册到 Base.metadata

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_db() -> None:
    await engine.dispose()
