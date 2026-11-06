"""学习资源请求模型（仅校验入参；响应由服务层统一序列化）。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["COMPUTER", "FINANCE_ACCOUNTING"]
Difficulty = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
Status = Literal["DRAFT", "PUBLISHED", "ARCHIVED"]


def _clean_list(value: list[str]) -> list[str]:
    seen: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in seen:
            seen.append(text)
    return seen


class LearningResourceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str | None = Field(
        default=None, min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$"
    )
    title: str = Field(min_length=1, max_length=160)
    category: Category
    summary: str = Field(default="", max_length=300)
    tags: list[str] = Field(default_factory=list, max_length=10)
    audience: list[str] = Field(default_factory=list, max_length=8)
    difficulty: Difficulty = "BEGINNER"
    estimated_minutes: int = Field(default=30, ge=1, le=1000)
    body_markdown: str = Field(min_length=1, max_length=200_000)
    status: Status = "DRAFT"
    sort_weight: int = Field(default=0, ge=-100_000, le=100_000)

    @field_validator("tags", "audience")
    @classmethod
    def _normalize_list(cls, value: list[str]) -> list[str]:
        return _clean_list(value)


class LearningResourceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: Category | None = None
    summary: str | None = Field(default=None, max_length=300)
    tags: list[str] | None = Field(default=None, max_length=10)
    audience: list[str] | None = Field(default=None, max_length=8)
    difficulty: Difficulty | None = None
    estimated_minutes: int | None = Field(default=None, ge=1, le=1000)
    body_markdown: str | None = Field(default=None, min_length=1, max_length=200_000)
    status: Status | None = None
    sort_weight: int | None = Field(default=None, ge=-100_000, le=100_000)

    @field_validator("tags", "audience")
    @classmethod
    def _normalize_list(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_list(value)


class ReferenceImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=512)


__all__ = [
    "Category",
    "Difficulty",
    "LearningResourceCreate",
    "LearningResourceUpdate",
    "ReferenceImportRequest",
    "Status",
]
