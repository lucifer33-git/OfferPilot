"""健康检查与启动期配置自检。"""

from __future__ import annotations

import pytest

from app.core.config import settings
from app.db.session import get_db
from app.main import app as fastapi_app

API = "/api/v1"


async def test_healthz_ok(client):
    response = await client.get("/healthz")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "ok"
    assert data["checks"]["database"]["ok"] is True
    assert "latency_ms" in data["checks"]["database"]

    prefixed = await client.get(f"{API}/healthz")
    assert prefixed.status_code == 200
    assert prefixed.json()["code"] == 0


async def test_healthz_db_down(client):
    class BrokenSession:
        async def execute(self, *_args, **_kwargs):
            raise RuntimeError("db down")

    async def broken_db():
        yield BrokenSession()

    fastapi_app.dependency_overrides[get_db] = broken_db
    try:
        response = await client.get("/healthz")
    finally:
        fastapi_app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 503
    assert response.json()["code"] == 90002
    assert "db down" not in response.text


def test_startup_rejects_sqlite_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "database_url", "sqlite+aiosqlite:///./app.db")
    monkeypatch.setattr(settings, "cors_allow_origins", "https://example.com")
    with pytest.raises(RuntimeError, match="SQLite"):
        settings.validate_runtime()


def test_startup_rejects_empty_cors_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "database_url", "mysql+aiomysql://user:pass@host/db")
    monkeypatch.setattr(settings, "cors_allow_origins", "")
    with pytest.raises(RuntimeError, match="CORS"):
        settings.validate_runtime()
