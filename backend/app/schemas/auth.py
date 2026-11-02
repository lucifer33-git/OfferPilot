"""登录注册请求/响应模型（严格模式：拒绝未知字段）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

PHONE_PATTERN = r"^1[3-9]\d{9}$"
CODE_PATTERN = r"^\d{6}$"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VerificationCodeRequest(StrictModel):
    phone: str = Field(pattern=PHONE_PATTERN)
    scene: str = Field(max_length=32)

    @field_validator("scene")
    @classmethod
    def _supported_scene(cls, value: str) -> str:
        if value != "REGISTER":
            raise ValueError("该验证码场景未开放")
        return value


class RegisterRequest(StrictModel):
    phone: str = Field(pattern=PHONE_PATTERN)
    code: str = Field(pattern=CODE_PATTERN)
    password: str = Field(min_length=8, max_length=64)
    nickname: str | None = Field(default=None, min_length=2, max_length=20)
    agree_terms: bool

    @field_validator("agree_terms")
    @classmethod
    def _must_agree(cls, value: bool) -> bool:
        if not value:
            raise ValueError("必须同意用户协议与隐私政策")
        return value


class LoginRequest(StrictModel):
    phone: str = Field(pattern=PHONE_PATTERN)
    password: str = Field(min_length=8, max_length=64)


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=10, max_length=4096)


class LogoutRequest(StrictModel):
    refresh_token: str = Field(min_length=10, max_length=4096)
    logout_all: bool = False


class AuthUser(BaseModel):
    """对外的用户对象：手机号一律脱敏。"""

    id: str
    phone: str
    nickname: str
    avatar_url: str | None = None
    status: str
    created_at: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class AuthPayload(BaseModel):
    user: AuthUser
    tokens: TokenPair
