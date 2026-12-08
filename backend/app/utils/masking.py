"""脱敏工具：任何响应与日志都不得输出完整手机号 / 邮箱。"""

from __future__ import annotations


def mask_phone(phone: str | None) -> str | None:
    """138****1234；无手机号返回 None。"""
    if not phone:
        return None
    if len(phone) != 11:
        return ""
    return f"{phone[:3]}****{phone[-4:]}"
