"""BYOK 请求模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import StrictModel

AIProvider = Literal["openai-compatible", "deepseek", "dashscope", "ollama"]


class AIConfigUpsert(StrictModel):
    provider: AIProvider
    base_url: str | None = Field(default=None, max_length=255)
    model_name: str | None = Field(default=None, max_length=128)
    # 更新时可省略：沿用已保存密钥（重新做一次连通性测试）
    api_key: str | None = Field(default=None, min_length=8, max_length=512)

    @model_validator(mode="after")
    def _normalize(self) -> AIConfigUpsert:
        self.base_url = self.base_url.strip() if self.base_url else None
        self.model_name = self.model_name.strip() if self.model_name else None
        self.api_key = self.api_key.strip() if self.api_key else None
        return self


class AIConfigTest(StrictModel):
    provider: AIProvider
    base_url: str | None = Field(default=None, max_length=255)
    model_name: str | None = Field(default=None, max_length=128)
    api_key: str | None = Field(default=None, min_length=8, max_length=512)

    @model_validator(mode="after")
    def _normalize(self) -> AIConfigTest:
        self.base_url = self.base_url.strip() if self.base_url else None
        self.model_name = self.model_name.strip() if self.model_name else None
        self.api_key = self.api_key.strip() if self.api_key else None
        return self
