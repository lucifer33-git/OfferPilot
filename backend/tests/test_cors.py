"""CORS 白名单：仅对配置的来源回显跨域头。"""

from __future__ import annotations

from httpx import AsyncClient

ORIGIN = "http://localhost:5173"


async def test_preflight_allows_configured_origin(client: AsyncClient):
    response = await client.options(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert "POST" in response.headers["access-control-allow-methods"]


async def test_normal_response_carries_cors_header(client: AsyncClient):
    response = await client.get("/api/v1/users/me", headers={"Origin": ORIGIN})
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert "X-Request-Id" in response.headers["access-control-expose-headers"]


async def test_unlisted_origin_is_rejected(client: AsyncClient):
    response = await client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
