"""脱敏工具：任何响应与日志都不得输出完整手机号 / 邮箱。"""

from __future__ import annotations


def mask_phone(phone: str) -> str:
    """138****1234。非法输入原样返回空串，避免越界。"""
    if len(phone) != 11:
        return ""
    return f"{phone[:3]}****{phone[-4:]}"


def mask_email(email: str | None) -> str | None:
    """a***@example.com。"""
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    head = local[:1] if local else ""
    return f"{head}***@{domain}"
