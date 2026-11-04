"""用户模型密钥的对称加密与指纹去重。

- 加密密钥只来自环境变量 `AI_CONFIG_ENCRYPTION_KEY`（Fernet，44 字符 base64）；
- 数据库中只存密文与不可逆指纹，接口与日志都不出现明文；
- 缺少加密密钥时保存配置会失败并给出可读提示，但读取失败只会触发降级，不会 500。
"""

from __future__ import annotations

import hmac
import os
from hashlib import sha256
from typing import Protocol

from cryptography.fernet import Fernet, InvalidToken

ENCRYPTION_KEY_ENV = "AI_CONFIG_ENCRYPTION_KEY"


class CipherKeyMissing(RuntimeError):
    """未配置加密密钥，无法安全落库。"""


class SecretCipher(Protocol):
    def encrypt(self, plaintext: str) -> str: ...

    def decrypt(self, token: str) -> str: ...

    def fingerprint(self, plaintext: str) -> str: ...


class FernetCredentialCipher:
    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode("utf-8"))
        self._key_bytes = key.encode("utf-8")

    @classmethod
    def from_env(cls) -> FernetCredentialCipher:
        key = os.getenv(ENCRYPTION_KEY_ENV)
        if not key:
            raise CipherKeyMissing(
                "未配置 AI_CONFIG_ENCRYPTION_KEY，无法加密用户模型密钥；"
                "请用 Fernet.generate_key() 生成后注入环境变量"
            )
        try:
            return cls(key)
        except (ValueError, TypeError) as exc:
            raise CipherKeyMissing(
                "AI_CONFIG_ENCRYPTION_KEY 格式非法，应为 Fernet base64 密钥"
            ) from exc

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, token: str) -> str:
        try:
            return self._fernet.decrypt(token.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise ValueError("密钥密文无法解密（可能更换了加密密钥）") from exc

    def fingerprint(self, plaintext: str) -> str:
        """HMAC 指纹：同一密钥稳定一致，且无法反推或跨实例猜测。"""

        return hmac.new(self._key_bytes, plaintext.encode("utf-8"), sha256).hexdigest()
