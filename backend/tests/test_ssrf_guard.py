"""AI 配置 SSRF 防护：私网/元数据/协议/重定向/DNS rebinding 单测。"""

from __future__ import annotations

import httpcore
import httpx
import pytest

from app.core.errors import ApiError
from app.core.ssrf import (
    PinnedTarget,
    build_pinned_sync_transport,
    build_pinned_transport,
    resolve_public_target,
)
from app.services import ai_config as ai_service

BLOCKED = "该地址不被允许"


async def _resolver(*_args, **_kwargs) -> list[str]:
    return ["8.8.8.8", "2001:4860:4860::8888"]


async def _private_resolver(*_args, **_kwargs) -> list[str]:
    return ["8.8.8.8", "10.0.0.1"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1/v1",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/v1",
        "https://192.168.1.1/v1",
        "https://0.0.0.0/v1",
        "https://255.255.255.255/v1",
        "https://[::1]/v1",
        "https://[fc00::1]/v1",
        "https://[fe80::1]/v1",
        "file:///etc/passwd",
        "https://user:pass@example.com/v1",
        "http://api.example.com/v1",
        "https://localhost/v1",
    ],
)
async def test_blocks_unsafe_addresses(url: str):
    with pytest.raises(ApiError) as exc:
        await resolve_public_target(url, resolver=_resolver)
    assert exc.value.code == 60008
    assert exc.value.message == BLOCKED


@pytest.mark.asyncio
async def test_blocks_hostname_resolving_to_private_ip():
    with pytest.raises(ApiError) as exc:
        await resolve_public_target(
            "https://api.example.com/v1", resolver=_private_resolver
        )
    assert exc.value.code == 60008
    assert exc.value.message == BLOCKED


@pytest.mark.asyncio
async def test_allows_public_https_and_pins_ipv4():
    target = await resolve_public_target(
        "https://api.example.com/v1/chat/completions", resolver=_resolver
    )
    assert target.host == "api.example.com"
    assert target.port == 443
    assert target.ip == "8.8.8.8"
    assert target.host_header == "api.example.com"
    assert target.url.startswith("https://api.example.com/v1/chat/completions")


@pytest.mark.asyncio
async def test_http_allowed_only_for_explicit_host():
    target = await resolve_public_target(
        "http://api.example.com/v1",
        allow_http_hosts={"api.example.com"},
        resolver=_resolver,
    )
    assert target.scheme == "http"
    assert target.port == 80


@pytest.mark.asyncio
async def test_private_host_requires_explicit_allowlist():
    """本机/内网网关只在显式放行后可调用，默认仍拒绝。"""
    url = "http://127.0.0.1:11434/v1/chat/completions"
    with pytest.raises(ApiError) as exc:
        await resolve_public_target(url)
    assert exc.value.code == 60008

    target = await resolve_public_target(url, allow_private_hosts={"127.0.0.1"})
    assert target.ip == "127.0.0.1"
    assert target.scheme == "http"


@pytest.mark.asyncio
async def test_private_allowlist_never_permits_metadata_address():
    with pytest.raises(ApiError) as exc:
        await resolve_public_target(
            "http://169.254.169.254/latest", allow_private_hosts={"169.254.169.254"}
        )
    assert exc.value.code == 60008


@pytest.mark.asyncio
async def test_transport_pins_validated_ip():
    target = PinnedTarget(
        url="https://api.example.com/v1/chat/completions",
        scheme="https",
        host="api.example.com",
        port=443,
        ip="8.8.8.8",
    )
    transport = build_pinned_transport(target)
    assert transport._pool._network_backend._ip == "8.8.8.8"
    await transport.aclose()


def test_sync_transport_builds_and_pins_validated_ip():
    """回归：httpcore 1.0.9 没有 SyncConnectionPool，构造同步 transport 不能抛错。"""
    target = PinnedTarget(
        url="https://api.example.com/v1/chat/completions",
        scheme="https",
        host="api.example.com",
        port=443,
        ip="8.8.8.8",
    )
    transport = build_pinned_sync_transport(target)
    assert transport._pool._network_backend._ip == "8.8.8.8"

    client = httpx.Client(transport=transport)
    try:
        assert client._transport is transport
    finally:
        client.close()


def test_httpcore_exports_sync_and_async_pool_classes():
    """锁住两个连接池类名：拼写错了应该在测试里暴露，而不是线上 43ms 失败。"""
    assert hasattr(httpcore, "ConnectionPool")
    assert hasattr(httpcore, "AsyncConnectionPool")


class _FakeResponse:
    def __init__(self, status_code: int, headers: dict[str, str] | None = None):
        self.status_code = status_code
        self.headers = headers or {}

    def json(self) -> dict:
        return {}


class _FakeClient:
    last_kwargs: dict = {}
    calls: list[str] = []

    def __init__(self, **kwargs):
        _FakeClient.last_kwargs = kwargs
        _FakeClient.calls = []
        self.outcome = _FakeClient.outcome

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def post(self, url, *_args, **_kwargs):
        _FakeClient.calls.append(str(url))
        return self.outcome


async def _fake_target(*_args, **_kwargs) -> PinnedTarget:
    return PinnedTarget(
        url="https://api.example.com/v1/chat/completions",
        scheme="https",
        host="api.example.com",
        port=443,
        ip="8.8.8.8",
    )


@pytest.mark.asyncio
async def test_probe_refuses_redirect(monkeypatch):
    monkeypatch.setattr(ai_service, "resolve_public_target", _fake_target)
    monkeypatch.setattr(
        ai_service.httpx, "AsyncClient", lambda **kw: _FakeClient(**kw)
    )
    _FakeClient.outcome = _FakeResponse(
        302, headers={"location": "http://169.254.169.254/latest/meta-data/"}
    )
    with pytest.raises(ApiError) as exc:
        await ai_service._probe(
            "deepseek", "https://api.example.com/v1", "deepseek-chat", "sk-test"
        )
    assert exc.value.code == 60008
    assert exc.value.message == BLOCKED
    assert _FakeClient.last_kwargs["follow_redirects"] is False
    # 只请求一次，绝不跟随 Location 去访问内网地址
    assert _FakeClient.calls == ["https://api.example.com/v1/chat/completions"]


@pytest.mark.asyncio
async def test_probe_allows_public_address(monkeypatch):
    monkeypatch.setattr(ai_service, "resolve_public_target", _fake_target)
    monkeypatch.setattr(
        ai_service.httpx, "AsyncClient", lambda **kw: _FakeClient(**kw)
    )
    _FakeClient.outcome = _FakeResponse(200)
    await ai_service._probe(
        "deepseek", "https://api.example.com/v1", "deepseek-chat", "sk-test"
    )
    assert _FakeClient.last_kwargs["follow_redirects"] is False
    assert _FakeClient.last_kwargs["trust_env"] is False
    assert isinstance(_FakeClient.last_kwargs["transport"], httpx.AsyncBaseTransport)
