"""登录注册请求/响应模型（严格模式：拒绝未知字段）。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PHONE_PATTERN = r"^1[3-9]\d{9}$"
CODE_PATTERN = r"^\d{6}$"
STUDENT_ID_MIN_LENGTH = 4
STUDENT_ID_MAX_LENGTH = 32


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
    """注册请求：`method` 区分短信通道（默认）与公测学号直注通道。

    - method=sms：必须 phone + code（沿用原行为）
    - method=student_id：必须 student_id（公测开关关闭时该通道不可用）
    """

    method: Literal["sms", "student_id"] = "sms"
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    code: str | None = Field(default=None, pattern=CODE_PATTERN)
    student_id: str | None = Field(
        default=None, min_length=STUDENT_ID_MIN_LENGTH, max_length=STUDENT_ID_MAX_LENGTH
    )
    password: str = Field(min_length=8, max_length=64)
    nickname: str | None = Field(default=None, min_length=2, max_length=20)
    # 邀请码业务上必填：这里保持可选，交给业务层返回独立错误码 30012
    invite_code: str | None = Field(default=None, max_length=64)
    agree_terms: bool

    @field_validator("agree_terms")
    @classmethod
    def _must_agree(cls, value: bool) -> bool:
        if not value:
            raise ValueError("必须同意用户协议与隐私政策")
        return value

    @model_validator(mode="after")
    def _check_required_by_method(self) -> RegisterRequest:
        if self.method == "student_id":
            if not self.student_id:
                raise ValueError("学号注册必须提供学号")
            if self.phone or self.code:
                raise ValueError("学号注册不接受手机号与验证码字段")
        else:
            if not self.phone or not self.code:
                raise ValueError("短信注册必须提供手机号与验证码")
            if self.student_id:
                raise ValueError("短信注册不接受学号字段")
        return self


class LoginRequest(StrictModel):
    """登录：`phone` 与 `student_id` 二选一（学号注册用户没有手机号）。"""

    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    student_id: str | None = Field(
        default=None, min_length=STUDENT_ID_MIN_LENGTH, max_length=STUDENT_ID_MAX_LENGTH
    )
    password: str = Field(min_length=8, max_length=64)

    @model_validator(mode="after")
    def _exactly_one_identity(self) -> LoginRequest:
        provided = [value for value in (self.phone, self.student_id) if value]
        if len(provided) != 1:
            raise ValueError("手机号与学号必须且只能提供一个")
        return self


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
    """对外的用户对象：手机号与学号一律脱敏（学号保留前后各 2 位）。"""

    id: str
    phone: str | None = None
    student_id: str | None = None
    nickname: str
    avatar_url: str | None = None
    status: str
    # 权限角色：USER / SCHOOL_ADMIN / SUPER_ADMIN
    role: str
    # 学校标识：SUFE / BUPT / WHUT；由注册邀请码决定，前端按它展示「本校」
    school_code: str | None = None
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
