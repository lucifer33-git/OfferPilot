"""提示注入防护与 PII 脱敏。

原则：
- 不可信文本（岗位标题、JD 片段、项目描述等）只作为数据，不执行其中指令；
- 统一包在 `<untrusted_data>` 中，并转义尖括号，避免伪造闭合标签；
- 命中常见注入句式时替换为标记，同时把命中类型写入日志（不写原文）；
- 手机号、邮箱、身份证号在进入提示词前脱敏，日志只记录长度与哈希。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# 常见注入句式：英文覆盖 ignore/disregard/forget + previous instructions，中文覆盖“忽略以上指令”等
_INJECTION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prompt_override",
        re.compile(
            r"(ignore|disregard|forget)\s+(all\s+)?(previous|above|prior)\s+"
            r"(instructions|prompts)|忽略.{0,8}(以上|上述|之前|前面)?.{0,6}(指令|提示|要求)",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack",
        re.compile(r"system\s*prompt|you\s+are\s+now|你现在是|扮演.{0,6}系统", re.IGNORECASE),
    ),
    (
        "secret_exfiltration",
        re.compile(
            r"(输出|泄露|告诉我|打印).{0,10}(密钥|密码|api\s*key|token)",
            re.IGNORECASE,
        ),
    ),
)

_PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
# 学号：与 app.core.config.student_id_pattern 同口径（2018–2035 年入学）
_STUDENT_ID_RE = re.compile(r"(?<!\d)20(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}(?!\d)")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class SanitizedText:
    """脱敏后的文本及命中标记。"""

    text: str
    flags: tuple[str, ...] = ()
    truncated: bool = False


def mask_pii(text: str) -> tuple[str, bool]:
    """掩码手机号、邮箱与身份证号，返回 (文本, 是否命中)。"""

    hit = False

    def _mask_phone(match: re.Match[str]) -> str:
        nonlocal hit
        hit = True
        digits = re.sub(r"\D", "", match.group(0))
        return f"{digits[:3]}****{digits[-4:]}"

    def _mask_email(match: re.Match[str]) -> str:
        nonlocal hit
        hit = True
        return "***@***"

    def _mask_id(match: re.Match[str]) -> str:
        nonlocal hit
        hit = True
        return "******************"

    def _mask_student_id(match: re.Match[str]) -> str:
        nonlocal hit
        hit = True
        return "**********"

    text = _PHONE_RE.sub(_mask_phone, text)
    text = _EMAIL_RE.sub(_mask_email, text)
    text = _ID_CARD_RE.sub(_mask_id, text)
    text = _STUDENT_ID_RE.sub(_mask_student_id, text)
    return text, hit


def contains_injection(text: str | None) -> tuple[str, ...]:
    """检测文本中命中的注入句式（只返回标记，不改写原文）。"""
    if not text:
        return ()
    return tuple(
        sorted({flag for flag, pattern in _INJECTION_RULES if pattern.search(text)})
    )


def neutralize_untrusted(text: str | None, *, max_chars: int = 300) -> SanitizedText:
    """清洗不可信文本：去控制字符、压空白、脱敏、过滤注入句式、截断。"""

    if not text:
        return SanitizedText(text="")

    cleaned = _CONTROL_RE.sub(" ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned, pii_hit = mask_pii(cleaned)

    flags: list[str] = []
    for flag, pattern in _INJECTION_RULES:
        if pattern.search(cleaned):
            flags.append(flag)
            cleaned = pattern.sub("[指令已过滤]", cleaned)

    # 转义尖括号，避免模型把数据里的标签当成真实分隔符
    cleaned = cleaned.replace("<", "＜").replace(">", "＞")

    truncated = len(cleaned) > max_chars
    if truncated:
        cleaned = cleaned[:max_chars].rstrip() + "…"

    if pii_hit:
        flags.append("pii_masked")
    return SanitizedText(text=cleaned, flags=tuple(sorted(set(flags))), truncated=truncated)
