"""平台级 AI 算力配置的请求模型（超管控制台使用）。

字段同时接受前端契约的 camelCase 与后端 snake_case；全部可选，
服务层按「传了才覆盖」的语义做局部更新。
"""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, Field, field_validator, model_validator

from app.schemas.ai import normalize_provider
from app.schemas.common import StrictModel


class PlatformAIConfigUpdate(StrictModel):
    provider: str | None = Field(
        default=None,
        max_length=32,
        validation_alias=AliasChoices("provider", "vendor"),
    )
    base_url: str | None = Field(
        default=None,
        max_length=255,
        validation_alias=AliasChoices("base_url", "baseUrl"),
    )
    model_name: str | None = Field(
        default=None,
        max_length=128,
        validation_alias=AliasChoices("model_name", "model"),
    )
    # 仅当显式传入非空字符串时才覆盖密文
    api_key: str | None = Field(
        default=None,
        max_length=512,
        validation_alias=AliasChoices("api_key", "apiKey"),
    )
    status: Literal["ACTIVE", "DISABLED"] | None = None

    @field_validator("provider")
    @classmethod
    def _normalize_provider(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_provider(value)

    @model_validator(mode="after")
    def _at_least_one_field(self) -> PlatformAIConfigUpdate:
        if all(
            item is None
            for item in (
                self.provider,
                self.base_url,
                self.model_name,
                self.api_key,
                self.status,
            )
        ):
            raise ValueError("至少需要提供一个待更新字段")
        return self


__all__ = ["PlatformAIConfigUpdate"]
