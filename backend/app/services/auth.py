"""认证服务：注册、登录、刷新轮换、登出。

业务规则见 docs/api/10-auth.md；关键约束：
- 登录失败文案统一，账号不存在时也执行一次 Argon2 校验（防时序枚举）。
- 刷新令牌一次性轮换；宽限期内重复提交返回同一组令牌，超过宽限视为泄露并全端下线。
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, update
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
from app.models import User, UserRole, UserSession, UserStatus
from app.schemas.auth import AuthUser, LoginRequest, RegisterRequest, TokenPair
from app.services import admin as admin_service
from app.services import verification as verification_service
from app.utils.context import iso_now, utcnow
from app.utils.masking import mask_phone, mask_student_id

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


def validate_password_policy(password: str, account: str) -> None:
    if password == account:
        raise ApiError(30004)
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ApiError(30004)
    if password.lower() in WEAK_PASSWORDS:
        raise ApiError(30004)


def _default_nickname(account: str) -> str:
    return f"同学_{account[-4:]}"


def _load_student_id_whitelist() -> set[str]:
    path = Path(settings.student_id_whitelist_file)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        # 配置了白名单但读取失败：fail-closed，绝不放宽为「全部允许」
        raise ApiError(30009) from exc
    return {
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def normalise_student_id(raw: str) -> str:
    """按可配置规则校验学号；默认规则见 docs（4 位年份 + 6 位编号，共 10 位）。"""
    student_id = (raw or "").strip()
    if not re.fullmatch(settings.student_id_pattern, student_id):
        raise ApiError(30007)
    if settings.student_id_whitelist_file:
        allowed = _load_student_id_whitelist()
        if student_id not in allowed:
            # 与「已注册」使用同一错误码与文案，避免枚举白名单
            raise ApiError(30008)
    return student_id


def to_auth_user(user: User) -> AuthUser:
    return AuthUser(
        id=user.id,
        phone=mask_phone(user.phone),
        student_id=mask_student_id(user.student_id),
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        status=user.status,
        role=user.role,
        entitlement_type=user.entitlement_type,
        quota_remaining=user.quota_remaining,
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


async def enforce_registration_gate(
    db: AsyncSession, invite_code: str | None = None
) -> None:
    """公测闸门：总开关 + 邀请码 + 名额上限；两条注册通道共用同一套拒绝语义。

    错误码互相独立：注册关闭 30010、邀请码无效/停用 30012、名额已满 30011，
    不会混入账号或密码错误（30001/30004）。
    """
    if not settings.registration_open:
        raise ApiError(30010, "公测注册暂未开放，请留意后续通知")
    candidate = (invite_code or "").strip().casefold()
    if not candidate or candidate not in settings.enabled_beta_invite_codes:
        raise ApiError(30012, "邀请码无效或已停用，请核对后再试")
    if settings.beta_seat_limit > 0:
        total = (await db.scalar(select(func.count()).select_from(User))) or 0
        if total >= settings.beta_seat_limit:
            raise ApiError(
                30011,
                f"公测名额已满（上限 {settings.beta_seat_limit} 人），请留意后续开放通知",
            )


async def get_registration_status(db: AsyncSession) -> dict[str, int | bool | None]:
    """公开名额状态：只给聚合数字，不含任何用户信息。

    `seat_limit<=0` 表示不限量，此时 `seats_remaining` 为 null；
    名额已超发时（上限被调低）剩余量按 0 返回，不出现负数。
    """
    total = (await db.scalar(select(func.count()).select_from(User))) or 0
    limit = settings.beta_seat_limit
    remaining: int | None = max(limit - total, 0) if limit > 0 else None
    return {
        "registration_open": settings.registration_open,
        "seat_limit": limit,
        "registered_users": total,
        "seats_remaining": remaining,
        "invite_code_required": True,
    }


async def register(
    db: AsyncSession, payload: RegisterRequest, *, user_agent: str | None
) -> tuple[AuthUser, TokenPair]:
    await enforce_registration_gate(db, payload.invite_code)
    if payload.method == "student_id":
        return await _register_by_student_id(db, payload, user_agent=user_agent)
    if not settings.sms_registration_enabled:
        raise ApiError(30006)

    phone = payload.phone
    code = payload.code
    if not phone or not code:
        raise ApiError(30006)

    # 先做无副作用的校验，避免密码不合规 / 手机号已注册时把验证码提前烧掉
    existing = await db.scalar(select(User.id).where(User.phone == phone))
    if existing is not None:
        raise ApiError(30001)

    validate_password_policy(payload.password, phone)

    # 验证码与用户创建处于同一事务：后续写失败会回滚，验证码随之恢复可用
    await verification_service.consume_code(
        db,
        phone=phone,
        scene=verification_service.SCENE_REGISTER,
        code=code,
        commit=False,
    )

    user = User(
        phone=phone,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname or _default_nickname(phone),
        status=UserStatus.ACTIVE,
        role=UserRole.USER,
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

    admin_service.apply_bootstrap_admin(user)
    tokens = await _open_session(db, user_id=user.id, user_agent=user_agent)
    await db.commit()
    await db.refresh(user)
    return to_auth_user(user), tokens


async def _register_by_student_id(
    db: AsyncSession, payload: RegisterRequest, *, user_agent: str | None
) -> tuple[AuthUser, TokenPair]:
    """公测学号直注：绕过短信服务商；开关关闭时 fail-closed。"""
    if not settings.student_id_registration_enabled:
        raise ApiError(30006)

    student_id = normalise_student_id(payload.student_id or "")
    existing = await db.scalar(select(User.id).where(User.student_id == student_id))
    if existing is not None:
        # 与白名单未命中同码同文案：不暴露该学号是否存在
        raise ApiError(30008)

    validate_password_policy(payload.password, student_id)

    user = User(
        phone=None,
        student_id=student_id,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname or _default_nickname(student_id),
        status=UserStatus.ACTIVE,
        role=UserRole.USER,
        # 上财学生第一批用户享有免费额度（MVP 简单计数，不做流水）
        entitlement_type=settings.student_id_entitlement_type,
        quota_remaining=settings.student_id_default_quota_remaining,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:  # 并发注册同一学号
        await db.rollback()
        raise ApiError(30008) from exc

    admin_service.apply_bootstrap_admin(user)
    tokens = await _open_session(db, user_id=user.id, user_agent=user_agent)
    await db.commit()
    await db.refresh(user)
    return to_auth_user(user), tokens


def _record_login_failure(key: str) -> None:
    login_failures.record_failure(
        key,
        max_failures=settings.login_max_failures,
        window_seconds=settings.login_lock_seconds,
        lock_seconds=settings.login_lock_seconds,
    )


def _login_key(payload: LoginRequest, client_ip: str | None) -> str:
    """失败计数键：账号 + 来源 IP。

    只按账号计数会被攻击者用 10 次错误密码定向锁死受害者；绑定来源后，
    锁定只作用于「同一来源对该账号的连续失败」，与登录错误不可区分的目标一致。
    """
    source = client_ip or "unknown"
    if payload.student_id:
        # 学号是 PII：锁定键只保留哈希，避免内存/日志出现完整学号
        digest = hashlib.sha256(payload.student_id.encode("utf-8")).hexdigest()[:16]
        return f"student:{digest}|ip:{source}"
    return f"phone:{payload.phone}|ip:{source}"


async def login(
    db: AsyncSession,
    payload: LoginRequest,
    *,
    user_agent: str | None,
    client_ip: str | None = None,
) -> tuple[AuthUser, TokenPair]:
    key = _login_key(payload, client_ip)
    locked_for = login_failures.locked_for(key)
    if locked_for is not None:
        raise ApiError(20010, headers={"Retry-After": str(locked_for)})

    if payload.student_id:
        user = await db.scalar(select(User).where(User.student_id == payload.student_id))
    else:
        user = await db.scalar(select(User).where(User.phone == payload.phone))
    if user is None:
        burn_dummy_verification(payload.password)
        _record_login_failure(key)
        raise ApiError(20005)

    if user.status == UserStatus.DISABLED:
        raise ApiError(20006)

    if not verify_password(payload.password, user.password_hash):
        _record_login_failure(key)
        raise ApiError(20005)

    login_failures.reset(key)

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


async def _claim_rotation(
    db: AsyncSession,
    *,
    session_id: str,
    successor_jti: str,
    now: datetime,
) -> bool:
    """原子占位：只有仍未被轮换的会话才能写入后继，返回是否抢占成功。

    `UPDATE ... WHERE rotated_at IS NULL` 在 SQLite / MySQL 都是单条原子写：
    并发刷新时只有一个请求能拿到 rowcount=1，其余请求据此走宽限期复用分支，
    不会产生两条并行的刷新令牌链。`replaced_by` 的唯一索引是最终兜底。
    """
    result = await db.execute(
        update(UserSession)
        .where(UserSession.id == session_id, UserSession.rotated_at.is_(None))
        .values(rotated_at=now, replaced_by=successor_jti)
    )
    return bool(result.rowcount)


async def _refresh_rotated(
    db: AsyncSession,
    session: UserSession,
    *,
    user_id: str,
    now: datetime,
) -> TokenPair:
    """旧令牌已被轮换：新令牌尚未被使用时按延迟重试处理，一旦被实际使用则判定泄露。

    误伤场景（必须避免）：前端请求已成功轮换，但响应超时/丢失，客户端用旧令牌重试。
    此时后继令牌还没被任何人用过，重放旧令牌不应导致全端下线。
    """
    within_grace = (now - session.rotated_at).total_seconds() <= settings.refresh_grace_seconds
    successor = None
    if session.replaced_by:
        successor = await db.scalar(
            select(UserSession).where(UserSession.jti == session.replaced_by)
        )
    # 两种安全可复用情形：宽限期内（并发/快速重试），或后继令牌尚未被使用（响应丢失后重试）
    if (
        successor is not None
        and successor.revoked_at is None
        and (within_grace or successor.rotated_at is None)
    ):
        return _tokens_for_session(successor, user_id)
    await _revoke_all_sessions(db, user_id)
    await db.commit()
    raise ApiError(20004)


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
        return await _refresh_rotated(db, session, user_id=user_id, now=now)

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

    if not await _claim_rotation(
        db, session_id=session.id, successor_jti=successor.jti, now=now
    ):
        # 竞争失败：另一请求已完成轮换。丢弃本地后继，按宽限期复用胜者的令牌。
        await db.rollback()
        rotated = await db.scalar(select(UserSession).where(UserSession.jti == jti))
        if rotated is None:
            raise ApiError(20004)
        return await _refresh_rotated(db, rotated, user_id=user_id, now=now)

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
