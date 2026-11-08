"""保守的垃圾内容识别（团队招募与用户反馈共用同一套判定）。

只拦明显机器灌水，避免误伤正常提交：
- 链接数量异常；
- 命中垃圾营销关键词；
- 长文本字符种类过少，或同样的多行内容重复。
"""

from __future__ import annotations

import re

_URL_PATTERN = re.compile(r"https?://", re.IGNORECASE)
_SPAM_MARKERS = (
    "代写代发",
    "刷单",
    "博彩",
    "贷款秒批",
    "办证",
    "高额返利",
)


def looks_like_spam(
    *,
    blob_fields: list[str | None],
    repeat_check_fields: list[str | None],
) -> bool:
    blob = " ".join(value for value in blob_fields if value)
    if len(_URL_PATTERN.findall(blob)) > 5:
        return True
    lowered = blob.casefold()
    if any(marker in lowered for marker in _SPAM_MARKERS):
        return True
    for value in repeat_check_fields:
        text = (value or "").strip()
        if len(text) >= 30 and len(set(text)) <= max(4, len(text) // 30):
            return True
        if len(text) >= 30:
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            if len(lines) >= 4 and len(set(lines)) == 1:
                return True
    return False


__all__ = ["looks_like_spam"]
