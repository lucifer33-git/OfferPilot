"""密码哈希、JWT 签发/校验与摘要工具。

设计约束（docs/api/10-auth.md）：
- 密码 Argon2id；access 30 分钟，refresh 7 天；`typ` 声明区分两类令牌。
- 令牌签发对相同声明是确定性的（HS256），刷新宽限期内可重复生成同一组令牌。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from contextlib import suppress
from datetime import UTC, datetime

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error

from app.core.config import settings
from app.core.errors import ApiError

AUTH_AUDIENCE = "user"

_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# 用户不存在时同样执行一次校验，抹平时序差异（防账号枚举）
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing-equalisation")


def hash_password(raw_password: str) -> str:
    return _hasher.hash(raw_password)


def verify_password(raw_password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, raw_password)
    except (Argon2Error, ValueError):
        return False


def burn_dummy_verification(raw_password: str) -> None:
    """对固定哈希执行一次校验，使「用户不存在」分支耗时与正常校验一致。"""
    with suppress(Argon2Error, ValueError):
        _hasher.verify(_DUMMY_HASH, raw_password)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def new_jti() -> str:
    return uuid.uuid4().hex


def _encode(claims: dict[str, object]) -> str:
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _to_epoch(moment: datetime) -> int:
    """朴素 datetime 一律按 UTC 解释。

    不能用 `dt.timestamp()`：它会把 naive 时间当成本地时区，导致 iat/exp 偏移 8 小时。
    """
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return int(moment.timestamp())


def create_access_token(
    user_id: str, *, issued_at: datetime, jti: str | None = None
) -> tuple[str, str]:
    """返回 (token, jti)。相同 issued_at/jti 生成完全相同的令牌。"""
    token_jti = jti or new_jti()
    iat = _to_epoch(issued_at)
    claims = {
        "sub": user_id,
        "aud": AUTH_AUDIENCE,
        "iss": settings.jwt_issuer,
        "typ": "access",
        "jti": token_jti,
        "iat": iat,
        "exp": iat + settings.access_token_ttl_seconds,
    }
    return _encode(claims), token_jti


def create_refresh_token(user_id: str, *, issued_at: datetime, jti: str) -> str:
    iat = _to_epoch(issued_at)
    claims = {
        "sub": user_id,
        "aud": AUTH_AUDIENCE,
        "iss": settings.jwt_issuer,
        "typ": "refresh",
        "jti": jti,
        "iat": iat,
        "exp": iat + settings.refresh_token_ttl_seconds,
    }
    return _encode(claims)


def decode_token(
    token: str,
    expected_typ: str,
    *,
    expired_code: int = 20003,
    invalid_code: int = 20002,
) -> dict[str, object]:
    """解析并校验令牌；类型不匹配一律按「令牌无效」处理，避免泄露类型信息。"""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            audience=AUTH_AUDIENCE,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "typ", "jti"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ApiError(expired_code) from exc
    except jwt.InvalidTokenError as exc:
        raise ApiError(invalid_code) from exc
    if payload.get("typ") != expected_typ:
        raise ApiError(invalid_code)
    return payload


def random_numeric_code(length: int = 6) -> str:
    upper = 10**length
    return str(secrets.randbelow(upper)).zfill(length)
