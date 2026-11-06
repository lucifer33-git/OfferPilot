"""社区发帖 / 评论请求模型。

前端历史字段使用 `content`，后端统一字段为 `body`，两者都接受；
发布前会做内容审核，字段长度上限与审核口径（docs/api/31-community.md）保持一致。
"""

from __future__ import annotations

from pydantic import AliasChoices, Field, field_validator

from app.schemas.common import StrictModel


class PostCreate(StrictModel):
    title: str = Field(min_length=2, max_length=120, description="帖子标题")
    body: str = Field(
        min_length=2,
        max_length=2000,
        validation_alias=AliasChoices("body", "content"),
        description="帖子正文，纯文本",
    )
    tags: list[str] = Field(default_factory=list, max_length=5, description="标签，最多 5 个")

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        result: list[str] = []
        for item in value:
            text = item.strip()
            if not text or len(text) > 16:
                continue
            if text not in result:
                result.append(text)
        return result


class CommentCreate(StrictModel):
    body: str = Field(
        min_length=2,
        max_length=1000,
        validation_alias=AliasChoices("body", "content"),
        description="评论正文，纯文本",
    )
