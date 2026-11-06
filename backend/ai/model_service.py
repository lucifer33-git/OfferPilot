"""BYOK 配置服务：保存前的连通性测试、加密落库、按用户实例化模型。

app 层负责表与路由；本模块只处理安全与业务语义，不依赖数据库。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from langchain_core.messages import HumanMessage, SystemMessage

from .config import AISettings
from .providers import ProviderError, build_chat_model
from .security import CipherKeyMissing, FernetCredentialCipher, SecretCipher
from .user_config import (
    ModelConfigPublicView,
    StoredUserModelConfig,
    UserModelConfig,
    UserModelConfigRepository,
)


@dataclass(frozen=True)
class ConnectivityResult:
    ok: bool
    reason: str
    message: str
    latency_ms: int = 0
    model: str | None = None


_ERROR_MESSAGES: dict[str, str] = {
    "auth_failed": "鉴权失败（401/403）：请检查 API Key 是否正确、是否过期",
    "model_not_found": "模型不存在或无权访问：请核对模型名或校内网关的模型标识",
    "network_unreachable": "网络不通：请检查 base_url、代理或校内网络",
    "timeout": "连接超时：请检查 base_url 与网络后重试",
    "rate_limited": "触发服务商限流：请稍后重试",
    "bad_request": "请求被拒绝：请核对 base_url 与模型名是否匹配",
    "server_error": "服务端错误：请稍后重试",
    "bad_response": "返回格式不符合 OpenAI 兼容规范：请确认 base_url 指向 /v1 兼容端点",
    "empty_response": "模型返回空内容：请更换模型后重试",
    "invalid_config": "模型配置不完整：请检查 base_url、模型名与密钥",
}


class ModelConfigError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


async def probe_model_config(
    config: UserModelConfig, settings: AISettings | None = None
) -> ConnectivityResult:
    """最小连通性测试：低 token、短超时、不重试，只返回可读结论。"""

    runtime = settings or AISettings.from_env()
    start = time.perf_counter()
    try:
        model = build_chat_model(config, runtime)
    except ValueError as exc:
        return ConnectivityResult(False, "invalid_config", str(exc), 0, config.model)

    # 连通性测试限制开销，避免误触发长文本计费
    model.request_timeout = min(runtime.request_timeout_seconds, 10.0)
    model.max_retries = 0
    model.max_output_tokens = 8
    model.temperature = 0.0

    messages = [
        SystemMessage(content="你是连通性测试助手，只回复 OK，不要输出其他内容。"),
        HumanMessage(content="ping"),
    ]
    try:
        reply = await asyncio.wait_for(
            asyncio.to_thread(model.invoke, messages), timeout=model.request_timeout + 2
        )
    except TimeoutError:
        return ConnectivityResult(
            False, "timeout", _ERROR_MESSAGES["timeout"], _elapsed_ms(start), config.model
        )
    except ProviderError as exc:
        kind = exc.kind if exc.kind in _ERROR_MESSAGES else "bad_response"
        return ConnectivityResult(
            False, kind, _ERROR_MESSAGES[kind], _elapsed_ms(start), config.model
        )
    except Exception:  # noqa: BLE001 连接测试不能把底层异常抛给接口
        return ConnectivityResult(
            False, "bad_response", _ERROR_MESSAGES["bad_response"], _elapsed_ms(start), config.model
        )

    content = getattr(reply, "content", "")
    if not str(content).strip():
        return ConnectivityResult(
            False,
            "empty_response",
            _ERROR_MESSAGES["empty_response"],
            _elapsed_ms(start),
            config.model,
        )
    return ConnectivityResult(True, "ok", "连接成功", _elapsed_ms(start), config.model)


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


Probe = Callable[[UserModelConfig], Awaitable[ConnectivityResult]]


class ModelConfigService:
    def __init__(
        self,
        repository: UserModelConfigRepository,
        *,
        cipher: SecretCipher | None = None,
        settings: AISettings | None = None,
        probe: Probe | None = None,
    ) -> None:
        self._repo = repository
        self._settings = settings or AISettings.from_env()
        self._probe = probe
        self._cipher = cipher

    def _get_cipher(self) -> SecretCipher:
        if self._cipher is None:
            try:
                self._cipher = FernetCredentialCipher.from_env()
            except CipherKeyMissing as exc:
                raise ModelConfigError("encryption_key_missing", str(exc)) from exc
        return self._cipher

    async def _run_probe(self, config: UserModelConfig) -> ConnectivityResult:
        if self._probe is not None:
            return await self._probe(config)
        return await probe_model_config(config, self._settings)

    async def test_connection(self, config: UserModelConfig) -> ConnectivityResult:
        return await self._run_probe(config)

    async def save(self, user_id: str, config: UserModelConfig) -> ModelConfigPublicView:
        if config.source == "request" or config.api_key is None:
            raise ModelConfigError("ephemeral_not_persisted", "仅本次使用的配置不会落库")

        result = await self._run_probe(config)
        if not result.ok:
            raise ModelConfigError("connectivity_failed", result.message)

        cipher = self._get_cipher()
        key = config.api_key.get_secret_value()
        fingerprint = cipher.fingerprint(key)
        owner = await self._repo.find_by_fingerprint(fingerprint)
        if owner is not None and owner != user_id:
            raise ModelConfigError("credential_in_use", "该密钥已被其他账号使用，请更换自己的密钥")

        now = datetime.now(UTC)
        record = StoredUserModelConfig(
            user_id=user_id,
            provider=config.provider,
            base_url=config.base_url,
            model=config.model,
            encrypted_api_key=cipher.encrypt(key),
            api_key_fingerprint=fingerprint,
            updated_at=now,
        )
        await self._repo.upsert(record)
        return self.public_view(record)

    async def get(self, user_id: str) -> UserModelConfig | None:
        stored = await self._repo.get(user_id)
        if stored is None:
            return None
        try:
            key = self._get_cipher().decrypt(stored.encrypted_api_key)
        except ModelConfigError:
            raise
        except ValueError as exc:
            raise ModelConfigError("decryption_failed", "密钥密文无法解密，请重新配置") from exc
        return UserModelConfig(
            provider=stored.provider,
            base_url=stored.base_url,
            model=stored.model,
            api_key=key,
            source="user",
        )

    async def resolve(
        self, user_id: str, ephemeral: UserModelConfig | None = None
    ) -> UserModelConfig | None:
        """优先使用请求级临时配置；否则读取该用户已保存配置。"""

        if ephemeral is not None:
            return ephemeral.model_copy(update={"source": "request"})
        return await self.get(user_id)

    async def delete(self, user_id: str) -> bool:
        return await self._repo.delete(user_id)

    async def get_public_view(self, user_id: str) -> ModelConfigPublicView:
        stored = await self._repo.get(user_id)
        if stored is None:
            return ModelConfigPublicView(configured=False, source="none")
        return self.public_view(stored)

    def public_view(self, stored: StoredUserModelConfig) -> ModelConfigPublicView:
        """只回传配置状态与非敏感字段，绝不包含密文、指纹或明文密钥。"""

        return ModelConfigPublicView(
            configured=True,
            source="user",
            provider=stored.provider,
            model=stored.model,
            base_url=stored.base_url,
            updated_at=stored.updated_at.isoformat(),
        )


__all__ = [
    "ConnectivityResult",
    "ModelConfigError",
    "ModelConfigService",
    "probe_model_config",
]
