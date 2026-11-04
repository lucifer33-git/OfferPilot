"""客户端来源地址解析：只在可信反向代理后面才采信 X-Forwarded-For。"""

from __future__ import annotations


def resolve_client_ip(
    peer_host: str | None,
    forwarded_for: str | None,
    trusted_proxies: frozenset[str],
) -> str:
    """返回用于限流的客户端 IP。

    - peer 不在可信代理列表（直连 / 不可信来源）时忽略 XFF，防止伪造头绕过限流；
    - peer 来自可信代理时，从右向左跳过可信代理，取第一个非可信地址（真实客户端）；
    - 无法判定（无 XFF 或整条链都是可信代理）时回退到 peer。
    """
    direct = (peer_host or "").strip() or "unknown"
    if not forwarded_for or direct not in trusted_proxies:
        return direct

    hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
    for hop in reversed(hops):
        if hop not in trusted_proxies:
            return hop
    return direct
