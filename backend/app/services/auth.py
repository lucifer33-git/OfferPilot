"""认证服务：注册、登录、刷新轮换、登出。

业务规则见 docs/api/10-auth.md；关键约束：
- 登录失败文案统一，账号不存在时也执行一次 Argon2 校验（防时序枚举）。
- 刷新令牌一次性轮换；宽限期内重复提交返回同一组令牌，超过宽限视为泄露并全端下线。
"""

from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.core.rate_limit import login_failures
from app.core.security import (
    burn_dummy_verification,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_jti,
    verify_password,
)
from app.models import User, UserSession, UserStatus
from app.schemas.auth import AuthUser, LoginRequest, RegisterRequest, TokenPair
from app.services import verification as verification_service
from app.utils.context import iso_now, utcnow
from app.utils.masking import mask_phone

WEAK_PASSWORDS = {
    "12345678",
    "123456789",
    "1234567890",
    "password",
    "password1",
    "passw0rd",
    "qwerty123",
    "abcdefgh",
    "aaaa1111",
}


def validate_password_policy(password: str, phone: str) -> None:
    if password == phone:
        raise ApiError(30004)
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ApiError(30004)
    if password.lower() in WEAK_PASSWORDS:
        raise ApiError(30004)


def _default_nickname(phone: str) -> str:
    return f"同学_{phone[-4:]}"


def to_auth_user(user: User) -> AuthUser:
    return AuthUser(
        id=user.id,
        phone=mask_phone(user.phone),
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        status=user.status,
        created_at=iso_now(user.created_at),
    )


def _tokens_for_session(session: UserSession, user_id: str) -> TokenPair:
    access_token, _ = create_access_token(
        user_id, issued_at=session.issued_at, jti=session.access_jti
    )
    refresh_token = create_refresh_token(user_id, issued_at=session.issued_at, jti=session.jti)
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_ttl_seconds,
    )


async def _open_session(db: AsyncSession, *, user_id: str, user_agent: str | None) -> TokenPair:
    now = utcnow()
    session = UserSession(
        user_id=user_id,
        jti=new_jti(),
        access_jti=new_jti(),
        issued_at=now,
        expires_at=now + timedelta(seconds=settings.refresh_token_ttl_seconds),
        user_agent=user_agent,
    )
    db.add(session)
    return _tokens_for_session(session, user_id)


async def register(
    db: AsyncSession, payload: RegisterRequest, *, user_agent: str | None
) -> tuple[AuthUser, TokenPair]:
    # 先做无副作用的校验，避免密码不合规 / 手机号已注册时把验证码提前烧掉
    existing = await db.scalar(select(User.id).where(User.phone == payload.phone))
    if existing is not None:
        raise ApiError(30001)

    validate_password_policy(payload.password, payload.phone)

    # 验证码与用户创建处于同一事务：后续写失败会回滚，验证码随之恢复可用
    await verification_service.consume_code(
        db,
        phone=payload.phone,
        scene=verification_service.SCENE_REGISTER,
        code=payload.code,
        commit=False,
    )

    user = User(
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname or _default_nickname(payload.phone),
        status=UserStatus.ACTIVE,
        # MVP 额度：新用户给固定次数；上财用户由运营改 SUFE_FREE（TODO：接入学校认证）
        entitlement_type=settings.default_entitlement_type,
        quota_remaining=settings.default_quota_remaining,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:  # 并发注册同一手机号
        await db.rollback()
        raise ApiError(30001) from exc

    tokens = await _open_session(db, user_id=user.id, user_agent=user_agent)
    await db.commit()
    await db.refresh(user)
    return to_auth_user(user), tokens


def _record_login_failure(phone: str) -> None:
    login_failures.record_failure(
        phone,
        max_failures=settings.login_max_failures,
        window_seconds=settings.login_lock_seconds,
        lock_seconds=settings.login_lock_seconds,
    )


async def login(
    db: AsyncSession, payload: LoginRequest, *, user_agent: str | None
) -> tuple[AuthUser, TokenPair]:
    locked_for = login_failures.locked_for(payload.phone)
    if locked_for is not None:
        raise ApiError(20010, headers={"Retry-After": str(locked_for)})

    user = await db.scalar(select(User).where(User.phone == payload.phone))
    if user is None:
        burn_dummy_verification(payload.password)
        _record_login_failure(payload.phone)
        raise ApiError(20005)

    if user.status == UserStatus.DISABLED:
        raise ApiError(20006)

    if not verify_password(payload.password, user.password_hash):
        _record_login_failure(payload.phone)
        raise ApiError(20005)

    login_failures.reset(payload.phone)

    if user.status == UserStatus.DEACTIVATED:
        user.status = UserStatus.ACTIVE

    tokens = await _open_session(db, user_id=user.id, user_agent=user_agent)
    await db.commit()
    await db.refresh(user)
    return to_auth_user(user), tokens


async def _revoke_all_sessions(db: AsyncSession, user_id: str) -> None:
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


async def refresh(db: AsyncSession, token: str) -> TokenPair:
    payload = decode_token(token, "refresh", expired_code=20004)
    jti = str(payload["jti"])
    user_id = str(payload["sub"])

    session = await db.scalar(select(UserSession).where(UserSession.jti == jti))
    if session is None or session.revoked_at is not None or session.user_id != user_id:
        raise ApiError(20004)

    user = await db.get(User, user_id)
    if user is None:
        raise ApiError(20004)
    if user.status == UserStatus.DISABLED:
        raise ApiError(20006)

    now = utcnow()

    if session.rotated_at is not None:
        within_grace = (now - session.rotated_at).total_seconds() <= settings.refresh_grace_seconds
        successor = None
        if session.replaced_by:
            successor = await db.scalar(
                select(UserSession).where(UserSession.jti == session.replaced_by)
            )
        if within_grace and successor is not None and successor.revoked_at is None:
            return _tokens_for_session(successor, user_id)
        # 超出宽限期复用旧令牌：判定为泄露，撤销该用户全部会话
        await _revoke_all_sessions(db, user_id)
        await db.commit()
        raise ApiError(20004)

    if session.expires_at <= now:
        session.revoked_at = now
        await db.commit()
        raise ApiError(20004)

    successor = UserSession(
        user_id=user_id,
        jti=new_jti(),
        access_jti=new_jti(),
        issued_at=now,
        expires_at=now + timedelta(seconds=settings.refresh_token_ttl_seconds),
        user_agent=session.user_agent,
    )
    db.add(successor)
    session.rotated_at = now
    session.replaced_by = successor.jti
    await db.commit()
    return _tokens_for_session(successor, user_id)


async def authenticate_access_token(db: AsyncSession, token: str) -> User:
    """校验 access 令牌并返回用户。

    access 令牌与会话绑定（`user_sessions.access_jti`），因此登出 / 撤销会话后
    令牌立即失效，不需要额外的黑名单表。
    """
    payload = decode_token(token, "access", expired_code=20003, invalid_code=20002)
    jti = str(payload["jti"])
    user_id = str(payload["sub"])

    session = await db.scalar(select(UserSession).where(UserSession.access_jti == jti))
    if session is None or session.revoked_at is not None or session.user_id != user_id:
        raise ApiError(20002)
    if session.expires_at <= utcnow():
        raise ApiError(20003)

    user = await db.get(User, user_id)
    if user is None or user.status == UserStatus.DEACTIVATED:
        raise ApiError(20002)
    if user.status == UserStatus.DISABLED:
        raise ApiError(20006)
    return user


async def logout(
    db: AsyncSession,
    token: str,
    *,
    logout_all: bool = False,
    access_token: str | None = None,
) -> int:
    """登出：幂等。令牌无效或已过期时同样返回 0，不阻断用户。

    携带 access_token 时同时撤销其所属会话，使该 access 立即失效。
    """
    try:
        payload = decode_token(token, "refresh", expired_code=20004)
    except ApiError:
        return 0

    jti = str(payload["jti"])
    user_id = str(payload["sub"])
    now = utcnow()

    session = await db.scalar(select(UserSession).where(UserSession.jti == jti))
    revoked = 0
    revoked_ids: set[str] = set()
    if session is not None and session.revoked_at is None:
        session.revoked_at = now
        revoked = 1
        revoked_ids.add(session.id)

    if access_token:
        try:
            access_payload = decode_token(access_token, "access", expired_code=20003)
        except ApiError:
            access_payload = None
        if access_payload is not None:
            access_session = await db.scalar(
                select(UserSession).where(UserSession.access_jti == str(access_payload["jti"]))
            )
            if (
                access_session is not None
                and access_session.revoked_at is None
                and access_session.id not in revoked_ids
            ):
                access_session.revoked_at = now
                revoked += 1

    if logout_all:
        result = await db.execute(
            update(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        revoked += result.rowcount or 0

    await db.commit()
    return revoked
