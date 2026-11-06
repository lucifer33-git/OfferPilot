"""轻量 markdown front-matter 解析（不引入 PyYAML 依赖）。

支持格式：

    ---
    id: python-foundation
    title: Python 基础
    category: COMPUTER
    tags: [Python, 编程基础]
    audience:
      - 实习
      - 应届
    difficulty: BEGINNER
    estimated_minutes: 45
    ---

    正文...
"""

from __future__ import annotations

from typing import Any


class FrontMatterError(ValueError):
    """front-matter 结构不可解析（缺结束标记、键值格式错误等）。"""


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(item) for item in inner.split(",") if item.strip()]
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if value.isdigit():
        return int(value)
    return value


def parse_markdown(text: str) -> tuple[dict[str, Any], str]:
    """返回 (metadata, body)。无 front-matter 时 metadata 为空。"""
    content = text.lstrip("\ufeff")
    if not content.startswith("---"):
        return {}, content.strip()

    lines = content.splitlines()
    if lines[0].strip() != "---":
        return {}, content.strip()

    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise FrontMatterError("front-matter 缺少结束标记 ---")

    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for line in lines[1:end]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if current_list_key and stripped.startswith("- "):
            meta.setdefault(current_list_key, [])
            meta[current_list_key].append(_parse_scalar(stripped[2:]))
            continue
        if ":" not in stripped:
            raise FrontMatterError(f"无法解析 front-matter 行：{stripped}")
        key, raw = stripped.split(":", 1)
        key = key.strip()
        raw = raw.strip()
        current_list_key = key if raw == "" else None
        meta[key] = [] if raw == "" else _parse_scalar(raw)

    body = "\n".join(lines[end + 1 :]).strip()
    return meta, body


__all__ = ["FrontMatterError", "parse_markdown"]
