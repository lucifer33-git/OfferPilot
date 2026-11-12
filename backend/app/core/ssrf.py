"""AI 配置的外发地址安全校验（SSRF / DNS rebinding 防护）。

规则：
- 只允许 https；http 仅在显式域名白名单内允许；
- 拒绝 userinfo、file://、单标签内网主机名、非法端口；
- 解析全部 A/AAAA 记录，任一命中 loopback/私网/链路本地/保留/广播/元数据地址即拒绝；
- 校验通过的 IP 会固定到连接层（httpx/httpcore 的 network backend），
  不让底层再次解析域名，避免 DNS rebinding；
- 不跟随重定向；
- 对外错误统一为「该地址不被允许」，不泄露内网解析结果。
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

import httpcore
import httpx

from app.core.errors import ApiError

BLOCKED_MESSAGE = "该地址不被允许"
MAX_URL_LENGTH = 2048
# 仅用于显式放行本机 Ollama 预设；默认不生效
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
# 即使主机被显式放行也永不外发的地址：云元数据、未指定、组播
_HARD_BLOCKED_ADDRESSES = frozenset({"169.254.169.254"})

Resolver = Callable[[str, int], Awaitable[list[str]]]


@dataclass(frozen=True)
class PinnedTarget:
    """校验后的目标：`url` 保留原域名（用于 TLS SNI/Host），`ip` 用于实际连接。"""

    url: str
    scheme: str
    host: str
    port: int
    ip: str

    @property
    def host_header(self) -> str:
        default_port = 443 if self.scheme == "https" else 80
        return self.host if self.port == default_port else f"{self.host}:{self.port}"


async def _default_resolver(host: str, port: int) -> list[str]:
    def _resolve() -> list[str]:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        return sorted({str(info[4][0]) for info in infos})

    try:
        return await asyncio.to_thread(_resolve)
    except OSError as exc:
        raise ApiError(60002, "无法解析该地址") from exc


def _is_blocked(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address, *, allow_private: bool = False
) -> bool:
    """默认拒绝一切非公网地址；仅在主机被显式放行时允许内网/回环。"""
    if str(address) in _HARD_BLOCKED_ADDRESSES:
        return True
    if address.is_multicast or address.is_unspecified:
        return True
    if allow_private:
        return False
    return (
        not address.is_global
        or address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
    )


def _parse(
    raw_url: str, *, allow_hosts: set[str] | None = None
) -> tuple[str, str, int, str]:
    candidate = (raw_url or "").strip()
    if not candidate or len(candidate) > MAX_URL_LENGTH or "\\" in candidate:
        raise ApiError(60008, BLOCKED_MESSAGE)
    parsed = urlsplit(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise ApiError(60008, BLOCKED_MESSAGE)
    if parsed.username or parsed.password:
        raise ApiError(60008, BLOCKED_MESSAGE)
    host = (parsed.hostname or "").lower()
    if not host or any(ch.isspace() for ch in host):
        raise ApiError(60008, BLOCKED_MESSAGE)
    allowed = {item.lower() for item in (allow_hosts or set())}
    if (host == "localhost" or host.endswith(".localhost")) and host not in allowed:
        raise ApiError(60008, BLOCKED_MESSAGE)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ApiError(60008, BLOCKED_MESSAGE) from exc
    if port is None:
        port = 443 if scheme == "https" else 80
    if not 1 <= port <= 65535:
        raise ApiError(60008, BLOCKED_MESSAGE)
    path = parsed.path or "/"
    return scheme, host, port, urlunsplit((scheme, parsed.netloc, path, parsed.query, ""))


async def resolve_public_target(
    raw_url: str,
    *,
    allow_http_hosts: set[str] | None = None,
    allow_private_hosts: set[str] | None = None,
    resolver: Resolver | None = None,
) -> PinnedTarget:
    """校验 URL 并返回固定连接目标；任何可疑情况统一抛 60008。

    `allow_private_hosts` 只对显式列出的主机放行内网/回环（本机 Ollama、
    局域网网关）；未列出的主机仍按公网规则严格校验。云元数据地址永远拒绝。
    """
    private_hosts = {item.lower() for item in (allow_private_hosts or set())}
    scheme, host, port, url = _parse(raw_url, allow_hosts=private_hosts)
    allowed_http = {item.lower() for item in (allow_http_hosts or set())}
    if scheme == "http" and host not in allowed_http and host not in private_hosts:
        raise ApiError(60008, BLOCKED_MESSAGE)

    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        addresses = [literal]
    else:
        if "." not in host and host not in private_hosts:
            raise ApiError(60008, BLOCKED_MESSAGE)
        addresses = await (resolver or _default_resolver)(host, port)
        if not addresses:
            raise ApiError(60002, "无法解析该地址")

    allow_private = host in private_hosts
    parsed_addresses = []
    for value in addresses:
        try:
            address = ipaddress.ip_address(value)
        except ValueError as exc:
            raise ApiError(60008, BLOCKED_MESSAGE) from exc
        if _is_blocked(address, allow_private=allow_private):
            raise ApiError(60008, BLOCKED_MESSAGE)
        parsed_addresses.append(address)

    ipv4 = [item for item in parsed_addresses if item.version == 4]
    chosen = ipv4[0] if ipv4 else parsed_addresses[0]
    return PinnedTarget(
        url=url,
        scheme=scheme,
        host=host,
        port=port,
        ip=str(chosen),
    )


class _PinnedNetworkBackend:
    """把 TCP 连接固定到已校验 IP；TLS SNI 与证书校验仍使用原域名。"""

    def __init__(self, ip: str) -> None:
        self._ip = ip
        self._backend = httpcore.AnyIOBackend()

    async def connect_tcp(
        self, host, port, timeout=None, local_address=None, socket_options=None
    ):
        return await self._backend.connect_tcp(
            self._ip,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )

    async def connect_unix_socket(self, path, timeout=None, socket_options=None):
        return await self._backend.connect_unix_socket(
            path, timeout=timeout, socket_options=socket_options
        )

    def sleep(self, seconds: float) -> Awaitable[None]:
        return self._backend.sleep(seconds)


def build_pinned_transport(target: PinnedTarget) -> httpx.AsyncBaseTransport:
    """构造固定 IP 的 httpx transport；不使用环境变量代理，避免绕过校验。"""
    transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)
    # httpx 0.28 未暴露 network_backend 参数；升级 httpx 时需要回归此实现。
    pool = getattr(transport, "_pool", None)
    if pool is None:
        raise ApiError(60008, BLOCKED_MESSAGE)
    transport._pool = httpcore.AsyncConnectionPool(
        ssl_context=httpx.create_ssl_context(verify=True, trust_env=False),
        network_backend=_PinnedNetworkBackend(target.ip),
        http1=True,
        http2=False,
    )
    return transport


class _SyncPinnedNetworkBackend:
    """同步版固定 IP 后端：供 AI 真实调用（在线程里同步执行）复用同一套校验结果。"""

    def __init__(self, ip: str) -> None:
        self._ip = ip
        self._backend = httpcore.SyncBackend()

    def connect_tcp(
        self, host, port, timeout=None, local_address=None, socket_options=None
    ):
        return self._backend.connect_tcp(
            self._ip,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )

    def connect_unix_socket(self, path, timeout=None, socket_options=None):
        return self._backend.connect_unix_socket(
            path, timeout=timeout, socket_options=socket_options
        )

    def sleep(self, seconds: float) -> None:
        self._backend.sleep(seconds)


def build_pinned_sync_transport(target: PinnedTarget) -> httpx.BaseTransport:
    """同步版固定 IP transport；同样关闭环境代理，避免绕过 SSRF 校验。"""
    transport = httpx.HTTPTransport(retries=0, trust_env=False)
    pool = getattr(transport, "_pool", None)
    if pool is None:
        raise ApiError(60008, BLOCKED_MESSAGE)
    # httpcore 1.x 的同步连接池叫 ConnectionPool；部分版本才提供
    # SyncConnectionPool 别名，这里做兼容，避免写死单一名字导致构造即失败。
    pool_class = getattr(httpcore, "SyncConnectionPool", None) or httpcore.ConnectionPool
    transport._pool = pool_class(
        ssl_context=httpx.create_ssl_context(verify=True, trust_env=False),
        network_backend=_SyncPinnedNetworkBackend(target.ip),
        http1=True,
        http2=False,
    )
    return transport
