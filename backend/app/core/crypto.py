"""用户自带模型配置（BYOK）的对称加密工具。

密钥只从环境变量 `AI_CONFIG_ENCRYPTION_KEY` 读取：
- 缺失时 `is_available()` 返回 False，上层把功能标记为「不可用」，不抛启动期异常；
- 支持直接传 Fernet key（44 字符 urlsafe base64），也支持任意口令（内部做 SHA-256 派生）；
- 明文密钥只在内存中短暂存在，不写日志、不进异常信息。
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def is_available() -> bool:
    return bool(settings.ai_config_encryption_key.strip())


def _fernet() -> Fernet:
    raw = settings.ai_config_encryption_key.strip()
    if not raw:
        raise RuntimeError("AI_CONFIG_ENCRYPTION_KEY 未配置")
    try:
        key = raw.encode()
        # 合法的 Fernet key 为 32 字节 urlsafe base64（44 字符）
        if len(raw) == 44:
            Fernet(key)
            return Fernet(key)
    except (ValueError, TypeError):
        pass
    derived = base64.urlsafe_b64encode(hashlib.sha256(raw.encode()).digest())
    return Fernet(derived)


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        # 不把密文或密钥写进异常，避免通过日志泄露
        raise ValueError("密钥解密失败，请重新保存 AI 配置") from exc


__all__ = ["decrypt_secret", "encrypt_secret", "is_available"]
