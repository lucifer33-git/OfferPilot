"""OpenAI 兼容 Chat Completions 适配器（DeepSeek / 百炼 / Ollama / 任意中转）。

不依赖供应商 SDK：只使用 httpx 发标准 `POST /chat/completions`，
密钥保存在 `SecretStr` 中，`repr` 与序列化默认遮蔽。
"""

from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import SecretStr

from app.core.config import settings
from app.core.errors import ApiError
from app.core.ssrf import (
    LOOPBACK_HOSTS,
    PinnedTarget,
    build_pinned_sync_transport,
    resolve_public_target,
)

from .base import ProviderError, classify_status


def _allowed_http_hosts() -> set[str]:
    hosts = {
        item.strip().lower()
        for item in settings.ai_http_allowed_hosts.split(",")
        if item.strip()
    }
    return hosts | {item.lower() for item in settings.platform_ai_allowed_host_set}


def _allowed_private_hosts(provider_name: str) -> set[str]:
    """本机/内网放行：显式环境变量 + ollama 预设的回环地址，公网仍严格校验。"""
    hosts = set(settings.ai_private_host_set)
    if provider_name == "ollama":
        hosts |= set(LOOPBACK_HOSTS)
    return hosts


def _resolve_target_sync(url: str, provider_name: str) -> PinnedTarget:
    """同步解析并校验外发地址；`_post` 运行在线程里，这里用独立事件循环。"""
    coro = resolve_public_target(
        url,
        allow_http_hosts=_allowed_http_hosts(),
        allow_private_hosts=_allowed_private_hosts(provider_name),
    )
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return str(content)


def _messages_to_payload(messages: list[BaseMessage]) -> list[dict[str, str]]:
    role_map = {"system": "system", "human": "user", "ai": "assistant"}
    payload: list[dict[str, str]] = []
    for message in messages:
        role = role_map.get(message.type, "user")
        payload.append({"role": role, "content": _content_to_text(message.content)})
    return payload


class OpenAICompatibleChatModel(BaseChatModel):
    provider_name: str = "openai-compatible"
    model_name: str
    base_url: str
    api_key: SecretStr
    request_timeout: float = 20.0
    max_retries: int = 2
    temperature: float = 0.2
    max_output_tokens: int = 1200
    # 最近一次调用的尝试次数，供调用日志使用
    last_attempts: int = 0

    @property
    def _llm_type(self) -> str:
        return "openai-compatible-chat"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "base_url": self.base_url,
        }

    def _build_payload(
        self, messages: list[BaseMessage], stop: list[str] | None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": _messages_to_payload(messages),
            "temperature": self.temperature,
            "max_tokens": self.max_output_tokens,
            "stream": False,
        }
        if stop:
            payload["stop"] = stop
        return payload

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = self.base_url.rstrip("/") + "/chat/completions"
        # 与 probe 一致：解析并校验目标地址，连接固定到校验后的 IP，禁用环境代理
        try:
            target = _resolve_target_sync(url, self.provider_name)
            transport = build_pinned_sync_transport(target)
        except ApiError as exc:
            # SSRF 校验失败按不可达处理，交给编排层降级，不向前端透出内网细节
            raise ProviderError("blocked", retryable=False) from exc
        headers = {
            "Authorization": f"Bearer {self.api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        with httpx.Client(
            timeout=self.request_timeout,
            transport=transport,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.post(target.url, json=payload, headers=headers)
        if response.status_code != 200:
            kind, retryable = classify_status(response.status_code)
            raise ProviderError(kind, retryable=retryable, status_code=response.status_code)
        try:
            data = response.json()
            return data
        except ValueError as exc:
            raise ProviderError("bad_response", retryable=False) from exc

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        payload = self._build_payload(messages, stop)
        last_error: ProviderError | None = None

        for attempt in range(self.max_retries + 1):
            self.last_attempts = attempt + 1
            try:
                data = self._post(payload)
            except ProviderError as exc:
                last_error = exc
            except httpx.TimeoutException:
                last_error = ProviderError("timeout", retryable=True)
            except httpx.HTTPError:
                last_error = ProviderError("network_unreachable", retryable=True)
            else:
                last_error = None
                try:
                    text = data["choices"][0]["message"]["content"]
                except (KeyError, IndexError, TypeError) as exc:
                    raise ProviderError("bad_response", retryable=False) from exc
                text = _content_to_text(text).strip()
                if not text:
                    raise ProviderError("empty_response", retryable=False)
                usage = data.get("usage") or {}
                usage_metadata = {
                    "input_tokens": int(usage.get("prompt_tokens") or 0),
                    "output_tokens": int(usage.get("completion_tokens") or 0),
                    "total_tokens": int(usage.get("total_tokens") or 0),
                }
                # finish_reason=length 表示被 max_tokens 截断，上层据此决定是否重试
                finish_reason = str(
                    (data["choices"][0] or {}).get("finish_reason") or ""
                )
                message = AIMessage(
                    content=text,
                    usage_metadata=usage_metadata,
                    response_metadata={"finish_reason": finish_reason},
                )
                return ChatResult(generations=[ChatGeneration(message=message)])

            if not last_error.retryable or attempt >= self.max_retries:
                break
            time.sleep(min(0.5 * (2**attempt), 4.0))

        assert last_error is not None
        raise last_error
