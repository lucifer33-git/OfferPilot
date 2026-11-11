"""学习资源请求模型（仅校验入参；响应由服务层统一序列化）。"""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

ResourceCategory = Literal[
    "COMPUTER",
    "FINANCE_ACCOUNTING",
    "ENGLISH_GRAMMAR",
    "MATH_CALCULUS",
    "MATH_LINEAR_ALGEBRA",
    "MATH_PROB_STATS",
]
# 岗位-技能映射仍只覆盖两类求职方向，公共课分类不可写入
JobCategory = Literal["COMPUTER", "FINANCE_ACCOUNTING"]
Difficulty = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
Status = Literal["DRAFT", "PUBLISHED", "ARCHIVED"]
ProfileStatus = Literal["ACTIVE", "DISABLED"]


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
    category: ResourceCategory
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
    category: ResourceCategory | None = None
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


class ResourceRequestCreate(BaseModel):
    """资料需求反馈：目标岗位必填，补充说明可选。

    兼容前端可能使用的几种字段名，避免入口已上线后因字段不一致 422。
    """

    model_config = ConfigDict(extra="forbid")

    target_job_title: str = Field(
        min_length=1,
        max_length=128,
        validation_alias=AliasChoices(
            "target_job_title", "targetJobTitle", "job_title", "target_job"
        ),
    )
    note: str = Field(
        default="",
        max_length=500,
        validation_alias=AliasChoices("note", "description", "remark"),
    )

    @field_validator("target_job_title", "note")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class JobSkillProfileUpdate(BaseModel):
    """岗位映射后台维护：只允许改可运营字段，role_key 不可变。"""

    model_config = ConfigDict(extra="forbid")

    role_name: str | None = Field(default=None, min_length=1, max_length=64)
    category: JobCategory | None = None
    aliases: list[str] | None = Field(default=None, max_length=20)
    skills: list[str] | None = Field(default=None, max_length=30)
    fallback_tags: list[str] | None = Field(default=None, max_length=20)
    status: ProfileStatus | None = None
    sort_weight: int | None = Field(default=None, ge=-100_000, le=100_000)

    @field_validator("aliases", "skills", "fallback_tags")
    @classmethod
    def _normalize_list(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_list(value)


__all__ = [
    "Difficulty",
    "JobCategory",
    "JobSkillProfileUpdate",
    "LearningResourceCreate",
    "LearningResourceUpdate",
    "ProfileStatus",
    "ReferenceImportRequest",
    "ResourceCategory",
    "ResourceRequestCreate",
    "Status",
]
