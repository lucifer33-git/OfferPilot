"""通用 Schema：严格模式基类与分页响应结构。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    """拒绝未知字段（契约要求字段级校验返回 10001）。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PageData(BaseModel):
    items: list[Any]
    page: int
    page_size: int
    total: int
    has_next: bool
