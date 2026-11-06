"""BYOK 请求模型。

字段同时接受前端契约的 camelCase（`baseUrl` / `model` / `apiKey`）与后端的
snake_case（`base_url` / `model_name` / `api_key`），避免历史调用方断链。
服务商名称允许前端的中文展示名（如「DeepSeek」「百炼」），落库前统一归一化。
"""

from __future__ import annotations

from pydantic import AliasChoices, Field, field_validator, model_validator

from app.schemas.common import StrictModel

# 服务商展示名 / 别名 -> 后端规范名
_PROVIDER_ALIASES: dict[str, str] = {
    "openai": "openai-compatible",
    "openai-compatible": "openai-compatible",
    "openai 兼容": "openai-compatible",
    "兼容": "openai-compatible",
    "deepseek": "deepseek",
    "dashscope": "dashscope",
    "qwen": "dashscope",
    "百炼": "dashscope",
    "阿里百炼": "dashscope",
    "阿里云百炼": "dashscope",
    "ollama": "ollama",
}


def normalize_provider(value: str) -> str:
    """把展示名归一到允许的服务商枚举；未知服务商给出可读的错误。"""
    normalized = _PROVIDER_ALIASES.get(value.strip().casefold())
    if normalized is None:
        raise ValueError("不支持的服务商，请选择 DeepSeek / 百炼 / Ollama / OpenAI 兼容")
    return normalized


class _AIConfigBase(StrictModel):
    provider: str = Field(max_length=32)
    # 前端用 camelCase，后端历史字段保留 snake_case，两者都接受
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
    # 允许空字符串：前端留空表示沿用已保存密钥；是否必填由服务层按服务商判断
    api_key: str | None = Field(
        default=None,
        max_length=512,
        validation_alias=AliasChoices("api_key", "apiKey"),
    )

    @field_validator("provider")
    @classmethod
    def _normalize_provider(cls, value: str) -> str:
        return normalize_provider(value)

    @model_validator(mode="after")
    def _normalize(self) -> _AIConfigBase:
        self.base_url = self.base_url.strip() if self.base_url else None
        self.model_name = self.model_name.strip() if self.model_name else None
        self.api_key = self.api_key.strip() if self.api_key else None
        return self


class AIConfigUpsert(_AIConfigBase):
    pass


class AIConfigTest(_AIConfigBase):
    pass
