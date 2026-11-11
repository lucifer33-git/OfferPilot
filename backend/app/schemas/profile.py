"""画像相关请求模型。"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.common import StrictModel

Gender = Literal["MALE", "FEMALE", "UNDISCLOSED"]
Degree = Literal["ASSOCIATE", "BACHELOR", "MASTER", "DOCTOR"]
SkillLevel = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]


class ProfileUpdate(StrictModel):
    """资料更新：学校为只读属性，刻意不在本模型声明。

    学校由注册邀请码写入 `users.school_code`，客户端传 `school` / `school_code`
    会命中 `StrictModel` 的 `extra="forbid"`，统一返回 `422/10001`（字段级
    `extra_forbidden`），而不是静默忽略，避免用户误以为修改成功。
    """

    nickname: str | None = Field(default=None, min_length=2, max_length=20)
    avatar_object_key: str | None = Field(default=None, max_length=512)
    real_name: str | None = Field(default=None, max_length=20)
    gender: Gender | None = None
    major: str | None = Field(default=None, max_length=64)
    degree: Degree | None = None
    graduation_year: int | None = Field(default=None, ge=2000, le=2035)
    city: str | None = Field(default=None, max_length=32)
    target_industries: list[str] | None = Field(default=None, max_length=3)
    target_job_titles: list[str] | None = Field(default=None, max_length=3)

    @field_validator("target_industries")
    @classmethod
    def _industry_codes(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value if item.strip()]
        if any(len(item) > 32 for item in cleaned):
            raise ValueError("行业 code 过长")
        return cleaned

    @field_validator("target_job_titles")
    @classmethod
    def _job_titles(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value if item.strip()]
        if any(len(item) > 32 for item in cleaned):
            raise ValueError("目标岗位名称过长")
        return cleaned


class EducationBase(StrictModel):
    school: str = Field(min_length=1, max_length=64)
    major: str = Field(min_length=1, max_length=64)
    degree: Degree
    start_date: date
    end_date: date | None = None
    is_current: bool = False
    gpa: float | None = Field(default=None, ge=0, le=5)
    description: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _check_dates(self):
        if self.is_current and self.end_date is not None:
            raise ValueError("在读经历不能填写结束日期")
        if not self.is_current and self.end_date is None:
            raise ValueError("非在读经历必须填写结束日期")
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("结束日期不能早于开始日期")
        return self


class EducationCreate(EducationBase):
    pass


class EducationUpdate(StrictModel):
    school: str | None = Field(default=None, min_length=1, max_length=64)
    major: str | None = Field(default=None, min_length=1, max_length=64)
    degree: Degree | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    gpa: float | None = Field(default=None, ge=0, le=5)
    description: str | None = Field(default=None, max_length=200)


class ProjectBase(StrictModel):
    name: str = Field(min_length=1, max_length=64)
    role: str = Field(min_length=1, max_length=32)
    start_date: date
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=1000)
    tech_stack: list[str] = Field(default_factory=list, max_length=20)
    highlights: list[str] = Field(default_factory=list, max_length=5)
    link: str | None = Field(default=None, max_length=512)

    @field_validator("tech_stack")
    @classmethod
    def _tech_items(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        if any(len(item) > 32 for item in cleaned):
            raise ValueError("技术栈条目过长")
        return cleaned

    @field_validator("highlights")
    @classmethod
    def _highlight_items(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        if any(len(item) > 100 for item in cleaned):
            raise ValueError("成果要点每条不超过 100 字")
        return cleaned

    @field_validator("link")
    @classmethod
    def _http_link(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(("http://", "https://")):
            raise ValueError("链接必须是 http(s) 地址")
        return value

    @model_validator(mode="after")
    def _check_dates(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("结束日期不能早于开始日期")
        return self


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    role: str | None = Field(default=None, min_length=1, max_length=32)
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=1000)
    tech_stack: list[str] | None = Field(default=None, max_length=20)
    highlights: list[str] | None = Field(default=None, max_length=5)
    link: str | None = Field(default=None, max_length=512)


class SkillItem(StrictModel):
    name: str = Field(min_length=1, max_length=64)
    level: SkillLevel


class SkillsUpdate(StrictModel):
    skills: list[SkillItem] = Field(max_length=50)
