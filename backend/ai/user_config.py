"""用户自带模型配置（BYOK）的数据结构与仓储抽象。

- `UserModelConfig` 是运行期视图，只在内存中短暂持有明文密钥；
- `StoredUserModelConfig` 是持久化视图，只含密文与指纹；
- 仓库以 Protocol 定义，app 层用 SQLAlchemy 实现，ai 层不依赖任何表名。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from urllib.parse import urlparse

from pydantic import Field, SecretStr, model_validator

from .schemas import StrictModel

ConfigSource = Literal["user", "request"]


class UserModelConfig(StrictModel):
    """一位用户的一次模型配置；`source="request"` 表示仅本次使用、不落库。"""

    provider: str = Field(default="openai", min_length=1, max_length=32)
    base_url: str | None = Field(default=None, max_length=512)
    model: str = Field(min_length=1, max_length=128)
    api_key: SecretStr | None = None
    source: ConfigSource = "user"

    @model_validator(mode="after")
    def _validate(self) -> UserModelConfig:
        key = self.api_key.get_secret_value().strip() if self.api_key else ""
        if not key and self.provider != "ollama":
            raise ValueError("非 Ollama 服务商必须填写 api_key")
        if self.base_url:
            parsed = urlparse(self.base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("base_url 必须是 http(s) 地址")
        elif self.provider not in {"deepseek", "qwen", "ollama", "openai"}:
            raise ValueError("未知服务商必须提供 base_url（如校内网关或中转地址）")
        return self


class ModelConfigPublicView(StrictModel):
    """对外回显：绝不包含 api_key，密文与指纹也不暴露。"""

    configured: bool
    source: Literal["none", "user", "request"]
    provider: str | None = None
    model: str | None = None
    base_url: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class StoredUserModelConfig:
    user_id: str
    provider: str
    base_url: str | None
    model: str
    encrypted_api_key: str
    api_key_fingerprint: str
    updated_at: datetime


class UserModelConfigRepository(Protocol):
    """app 层实现：可用 `user_model_configs` 表，api_key_fingerprint 建唯一索引。"""

    async def get(self, user_id: str) -> StoredUserModelConfig | None: ...

    async def upsert(self, record: StoredUserModelConfig) -> None: ...

    async def delete(self, user_id: str) -> bool: ...

    async def find_by_fingerprint(self, fingerprint: str) -> str | None:
        """返回持有该密钥指纹的 user_id；用于阻止同一 key 被多账号复用。"""
        ...


class InMemoryUserModelConfigRepository:
    """单元测试与本地演示用；生产请用 SQLAlchemy 实现。"""

    def __init__(self) -> None:
        self._by_user: dict[str, StoredUserModelConfig] = {}

    async def get(self, user_id: str) -> StoredUserModelConfig | None:
        return self._by_user.get(user_id)

    async def upsert(self, record: StoredUserModelConfig) -> None:
        self._by_user[record.user_id] = record

    async def delete(self, user_id: str) -> bool:
        return self._by_user.pop(user_id, None) is not None

    async def find_by_fingerprint(self, fingerprint: str) -> str | None:
        for record in self._by_user.values():
            if record.api_key_fingerprint == fingerprint:
                return record.user_id
        return None
