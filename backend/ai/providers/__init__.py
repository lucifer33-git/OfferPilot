"""模型工厂：`build_chat_model(UserModelConfig)` 是 app 层唯一需要的入口。"""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import SecretStr

from ..config import PROVIDER_PRESETS, AISettings
from ..user_config import UserModelConfig
from .base import (
    ProviderError,
    ProviderTarget,
    classify_status,
    resolve_server_provider,
)
from .openai_compatible import OpenAICompatibleChatModel

__all__ = [
    "OpenAICompatibleChatModel",
    "ProviderError",
    "ProviderTarget",
    "build_chat_model",
    "build_server_chat_model",
    "classify_status",
    "resolve_server_provider",
]


def _resolve_base_url(config: UserModelConfig) -> str:
    if config.base_url:
        return config.base_url
    preset = PROVIDER_PRESETS.get(config.provider)
    if preset is not None:
        return preset.base_url
    raise ValueError("未知服务商必须提供 base_url")


def build_chat_model(
    config: UserModelConfig, settings: AISettings | None = None
) -> BaseChatModel:
    """按用户配置实例化模型；未知服务商一律按 OpenAI 兼容处理。"""

    runtime = settings or AISettings.from_env()
    key = config.api_key.get_secret_value().strip() if config.api_key else ""
    return OpenAICompatibleChatModel(
        provider_name=config.provider,
        model_name=config.model,
        base_url=_resolve_base_url(config),
        api_key=SecretStr(key or "ollama"),
        request_timeout=runtime.request_timeout_seconds,
        max_retries=runtime.max_retries,
        temperature=runtime.temperature,
        max_output_tokens=runtime.max_output_tokens,
    )


def build_server_chat_model(settings: AISettings | None = None) -> BaseChatModel | None:
    """仅用于预生成脚本等离线批处理；用户请求不应调用此函数。"""

    runtime = settings or AISettings.from_env()
    target, _reason = resolve_server_provider(runtime)
    if target is None:
        return None
    return OpenAICompatibleChatModel(
        provider_name=target.name,
        model_name=target.model,
        base_url=target.base_url,
        api_key=SecretStr(target.api_key),
        request_timeout=runtime.request_timeout_seconds,
        max_retries=runtime.max_retries,
        temperature=runtime.temperature,
        max_output_tokens=runtime.max_output_tokens,
    )
