"""登录注册路由：验证码、注册、登录、刷新令牌、退出登录。"""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError, success
from app.core.rate_limit import (
    login_ip_limiter,
    register_ip_limiter,
    registration_status_ip_limiter,
    student_id_attempt_limiter,
    student_id_ip_limiter,
    verification_ip_limiter,
)
from app.db.session import get_db
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    VerificationCodeRequest,
)
from app.services import auth as auth_service
from app.services import verification as verification_service
from app.utils.net import resolve_client_ip

router = APIRouter(prefix="/auth", tags=["认证"])


def _client_ip(request: Request) -> str:
    """限流用的客户端地址；仅当对端在可信代理列表内时才读取 X-Forwarded-For。"""
    client = request.client
    return resolve_client_ip(
        client.host if client else None,
        request.headers.get("X-Forwarded-For"),
        settings.trusted_proxy_set,
    )


def _client_agent(request: Request) -> str | None:
    agent = request.headers.get("User-Agent")
    return agent[:255] if agent else None


def _bearer_token(request: Request) -> str | None:
    """从 Authorization 头取 access 令牌；缺失或格式不符时返回 None（登出不强制）。"""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _enforce(limiter, key: str, *, limit: int, window_seconds: int) -> None:
    retry_after = limiter.check(key, limit=limit, window_seconds=window_seconds)
    if retry_after is not None:
        raise ApiError(10004, headers={"Retry-After": str(retry_after)})


@router.get("/registration-status", summary="公测名额状态（公开只读）")
async def registration_status(request: Request, db: AsyncSession = Depends(get_db)):
    """无需登录；只返回聚合数字，不含任何用户信息。

    独立限流器只防高频刷，与注册/登录限额互不影响。
    """
    _enforce(
        registration_status_ip_limiter,
        f"ip:{_client_ip(request)}",
        limit=settings.registration_status_ip_limit_per_minute,
        window_seconds=60,
    )
    return success(await auth_service.get_registration_status(db))


@router.post("/verification-codes", summary="发送注册验证码")
async def send_verification_code(
    payload: VerificationCodeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not settings.registration_open:
        raise ApiError(30010, "公测注册暂未开放，请留意后续通知")
    if not settings.sms_registration_enabled:
        raise ApiError(30006)
    _enforce(
        verification_ip_limiter,
        f"ip:{_client_ip(request)}",
        limit=settings.verification_ip_limit_per_hour,
        window_seconds=3600,
    )
    code = await verification_service.issue_code(db, phone=payload.phone, scene=payload.scene)

    debug_code = code if settings.is_local and settings.sms_debug_mode else None
    return success(
        {
            "expires_in": settings.verification_code_ttl_seconds,
            "cooldown_seconds": settings.verification_code_cooldown_seconds,
            "debug_code": debug_code,
        }
    )


@router.post("/register", status_code=201, summary="用户注册（成功即登录）")
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # 公测总开关优先于通道开关：关闭时两条通道统一 30010，不因通道关闭而变成 30006
    await auth_service.enforce_registration_gate(db, payload.invite_code)
    _enforce(
        register_ip_limiter,
        f"ip:{_client_ip(request)}",
        limit=settings.register_ip_limit_per_hour,
        window_seconds=3600,
    )
    if payload.method == "student_id":
        if not settings.student_id_registration_enabled:
            raise ApiError(30006)
        _enforce(
            student_id_ip_limiter,
            f"ip:{_client_ip(request)}",
            limit=settings.student_id_ip_limit_per_hour,
            window_seconds=3600,
        )
        student_id = payload.student_id or ""
        digest = hashlib.sha256(student_id.encode("utf-8")).hexdigest()[:16]
        _enforce(
            student_id_attempt_limiter,
            f"sid:{digest}",
            limit=settings.student_id_attempt_limit_per_hour,
            window_seconds=3600,
        )
    user, tokens = await auth_service.register(db, payload, user_agent=_client_agent(request))
    body = {"user": user.model_dump(), "tokens": tokens.model_dump()}
    return success(
        body,
        message="created",
        status_code=201,
        headers={"Location": f"{settings.api_v1_prefix}/users/me"},
    )


@router.post("/login", summary="手机号 + 密码登录")
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _enforce(
        login_ip_limiter,
        f"ip:{_client_ip(request)}",
        limit=settings.login_ip_limit_per_minute,
        window_seconds=60,
    )
    user, tokens = await auth_service.login(
        db,
        payload,
        user_agent=_client_agent(request),
        client_ip=_client_ip(request),
    )
    return success({"user": user.model_dump(), "tokens": tokens.model_dump()})


@router.post("/refresh", summary="刷新令牌（轮换）")
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    tokens = await auth_service.refresh(db, payload.refresh_token)
    return success(tokens.model_dump())


@router.post("/logout", summary="退出登录")
async def logout(payload: LogoutRequest, request: Request, db: AsyncSession = Depends(get_db)):
    revoked_count = await auth_service.logout(
        db,
        payload.refresh_token,
        logout_all=payload.logout_all,
        access_token=_bearer_token(request),
    )
    return success({"revoked_count": revoked_count})
