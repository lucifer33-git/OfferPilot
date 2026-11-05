"""脱敏工具：任何响应与日志都不得输出完整手机号 / 邮箱 / 学号。"""

from __future__ import annotations


def mask_phone(phone: str | None) -> str | None:
    """138****1234；无手机号（学号注册用户）返回 None。"""
    if not phone:
        return None
    if len(phone) != 11:
        return ""
    return f"{phone[:3]}****{phone[-4:]}"


def mask_student_id(student_id: str | None) -> str | None:
    """保留前后各 2 位：20****34；过短时整体打码。"""
    if not student_id:
        return None
    if len(student_id) <= 4:
        return "*" * len(student_id)
    return f"{student_id[:2]}{'*' * (len(student_id) - 4)}{student_id[-2:]}"
