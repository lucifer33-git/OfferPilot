"""分页参数：page ≥ 1，page_size 1–100（超限直接 422，防深页与大批量扫描）。"""

from __future__ import annotations

from fastapi import Query

from app.core.config import settings


class PageParams:
    def __init__(
        self,
        page: int = Query(1, ge=1, le=100000, description="页码，从 1 开始"),
        page_size: int = Query(
            settings.pagination_default_size,
            ge=1,
            le=settings.pagination_max_size,
            description="每页条数，上限 100",
        ),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    def envelope(self, items: list, total: int) -> dict:
        return {
            "items": items,
            "page": self.page,
            "page_size": self.page_size,
            "total": total,
            "has_next": self.page * self.page_size < total,
        }
