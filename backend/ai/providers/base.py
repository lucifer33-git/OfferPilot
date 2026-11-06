"""Provider 抽象与错误分类。

对上层只暴露 `ProviderError` 的稳定 `kind`，不暴露原始响应体，
便于把错误翻译成可读提示，同时避免响应体中的密钥/内部信息外泄。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from ..config import AUTO_PROVIDER_ORDER, PROVIDER_PRESETS, AISettings


@dataclass(frozen=True)
class ProviderTarget:
    name: str
    model: str
    base_url: str
    api_key: str = field(repr=False)


class ProviderError(Exception):
    """模型调用错误；`kind` 取值见下方映射表。"""

    def __init__(
        self,
        kind: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        super().__init__(kind)
        self.kind = kind
        self.retryable = retryable
        self.status_code = status_code


# HTTP 状态码 → 可读错误类别（不保留原始响应体）
_STATUS_KIND = {
    400: ("bad_request", False),
    401: ("auth_failed", False),
    403: ("auth_failed", False),
    404: ("model_not_found", False),
    408: ("timeout", True),
    429: ("rate_limited", True),
}


def classify_status(status_code: int) -> tuple[str, bool]:
    if status_code in _STATUS_KIND:
        return _STATUS_KIND[status_code]
    if 500 <= status_code < 600:
        return "server_error", True
    return "bad_response", False


def resolve_server_provider(settings: AISettings) -> tuple[ProviderTarget | None, str | None]:
    """仅供预生成脚本/管理端批处理使用，**不用于用户请求**。

    用户请求必须使用用户自己的 `UserModelConfig`。
    """

    if settings.provider == "none":
        return None, "provider_disabled"

    if settings.provider == "auto":
        candidates = AUTO_PROVIDER_ORDER
    elif settings.provider in PROVIDER_PRESETS:
        candidates = (settings.provider,)
    else:
        return None, "provider_unknown"

    for name in candidates:
        preset = PROVIDER_PRESETS[name]
        if preset.keyless:
            # Ollama 只在显式配置地址或被手动指定时才启用
            base_url = os.getenv("OLLAMA_BASE_URL")
            if not base_url and settings.provider != "ollama":
                continue
            base_url = base_url or settings.base_url or preset.base_url
            model = settings.model or os.getenv("OLLAMA_MODEL") or preset.default_model
            api_key = "ollama"
        else:
            api_key = os.getenv(preset.key_env or "")
            if not api_key:
                continue
            base_url = settings.base_url or preset.base_url
            model = settings.model or preset.default_model

        if not model:
            return None, "model_not_configured"
        return ProviderTarget(name=name, model=model, base_url=base_url, api_key=api_key), None

    return None, "no_api_key"
