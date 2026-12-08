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
    """注册请求：手机号 + 短信验证码 + 密码。"""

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
    """登录：手机号 + 密码。"""

    phone: str = Field(pattern=PHONE_PATTERN)
    password: str = Field(min_length=8, max_length=64)


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=10, max_length=4096)


class PasswordChangeRequest(StrictModel):
    """修改密码：新密码长度与注册规则一致，强度与「不得与旧密码相同」由服务层校验。"""

    old_password: str = Field(min_length=8, max_length=64)
    new_password: str = Field(min_length=8, max_length=64)


class LogoutRequest(StrictModel):
    refresh_token: str = Field(min_length=10, max_length=4096)
    logout_all: bool = False


class AuthUser(BaseModel):
    """对外的用户对象：手机号一律脱敏。"""

    id: str
    phone: str | None = None
    nickname: str
    avatar_url: str | None = None
    status: str
    # 权限角色：USER / SCHOOL_ADMIN / SUPER_ADMIN
    role: str
    entitlement_type: str
    quota_remaining: int | None = None
    # 简历生成额度展示口径：UNLIMITED / FREE_WINDOW / QUOTA
    resume_quota_mode: str | None = None
    # 新人简历免费窗口：{active, ends_at, window_days}
    resume_free: dict | None = None
    created_at: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class AuthPayload(BaseModel):
    user: AuthUser
    tokens: TokenPair
