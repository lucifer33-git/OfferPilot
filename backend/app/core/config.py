"""应用配置：全部来自环境变量或 .env，禁止在代码中硬编码密钥。"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_PREFIX = "dev-only-insecure"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Agent-Job-Search API"
    app_version: str = "0.1.0"
    app_env: Literal["local", "test", "staging", "production"] = "local"
    api_v1_prefix: str = "/api/v1"

    # 持久化：MVP 使用 SQLite 异步驱动
    database_url: str = "sqlite+aiosqlite:///./app.db"
    db_echo: bool = False

    # 令牌
    jwt_secret: str = "dev-only-insecure-secret-change-me-32bytes!"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "job-assistant"
    access_token_ttl_seconds: int = 1800
    refresh_token_ttl_seconds: int = 604800
    refresh_grace_seconds: int = 5

    # 验证码
    verification_code_ttl_seconds: int = 300
    verification_code_cooldown_seconds: int = 60
    verification_code_daily_limit: int = 5
    sms_debug_mode: bool = True

    # 认证防刷
    login_max_failures: int = 10
    login_lock_seconds: int = 900
    login_ip_limit_per_minute: int = 5
    register_ip_limit_per_hour: int = 3
    verification_ip_limit_per_hour: int = 10

    @model_validator(mode="after")
    def _validate_secret(self) -> Settings:
        if self.app_env in {"staging", "production"} and self.jwt_secret.startswith(
            DEV_SECRET_PREFIX
        ):
            raise ValueError("生产环境必须通过环境变量 JWT_SECRET 注入独立密钥")
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET 长度不得少于 32 字符")
        return self

    @property
    def is_local(self) -> bool:
        return self.app_env in {"local", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
