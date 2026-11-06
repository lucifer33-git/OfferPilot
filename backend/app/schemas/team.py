"""团队招募申请：公开提交与管理员状态更新入参。"""

from __future__ import annotations

from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

TeamApplicationStatus = Literal["PENDING", "CONTACTED", "REJECTED"]


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip()


def _clean_roles(value: list[str]) -> list[str]:
    seen: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in seen:
            seen.append(text)
    return seen


class TeamApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64)
    student_id_or_department: str = Field(min_length=2, max_length=120)
    roles: list[str] = Field(min_length=1, max_length=6)
    skills_experience: str = Field(min_length=10, max_length=3000)
    weekly_hours: str = Field(min_length=1, max_length=32)
    contact: str = Field(min_length=3, max_length=120)
    portfolio_url: str | None = Field(default=None, max_length=512)
    extra_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("name", "student_id_or_department", "weekly_hours", "contact")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("不能为空白")
        return text

    @field_validator("skills_experience", "extra_notes")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        return _clean_text(value)

    @field_validator("roles")
    @classmethod
    def _normalise_roles(cls, value: list[str]) -> list[str]:
        roles = _clean_roles(value)
        if not roles:
            raise ValueError("至少选择一个意向角色")
        return roles

    @field_validator("portfolio_url")
    @classmethod
    def _validate_portfolio_url(cls, value: str | None) -> str | None:
        text = _clean_text(value)
        if not text:
            return None
        parsed = urlparse(text)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("作品链接必须是 http/https 地址")
        return text


class TeamApplicationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TeamApplicationStatus


__all__ = [
    "TeamApplicationCreate",
    "TeamApplicationStatus",
    "TeamApplicationUpdate",
]
