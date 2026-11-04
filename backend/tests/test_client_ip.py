"""可信代理场景下的客户端 IP 解析测试。"""

from __future__ import annotations

import pytest

from app.utils.net import resolve_client_ip

TRUSTED = frozenset({"127.0.0.1", "10.0.0.1"})


@pytest.mark.parametrize(
    ("peer", "forwarded_for", "expected"),
    [
        # 直连：无 XFF，直接使用 peer
        ("203.0.113.9", None, "203.0.113.9"),
        # 不可信来源伪造 XFF：必须被忽略
        ("203.0.113.9", "1.2.3.4", "203.0.113.9"),
        # 单层可信代理：取转发链中的真实客户端
        ("127.0.0.1", "203.0.113.9", "203.0.113.9"),
        # 多层代理：从右往左跳过可信代理，取第一个非可信地址
        ("127.0.0.1", "198.51.100.7, 203.0.113.9", "203.0.113.9"),
        ("127.0.0.1", "1.2.3.4, 10.0.0.1", "1.2.3.4"),
        # 来自可信代理但没有 XFF：回退到 peer
        ("127.0.0.1", None, "127.0.0.1"),
        # 无 peer 信息
        (None, None, "unknown"),
    ],
)
def test_resolve_client_ip(peer: str | None, forwarded_for: str | None, expected: str) -> None:
    assert resolve_client_ip(peer, forwarded_for, TRUSTED) == expected
