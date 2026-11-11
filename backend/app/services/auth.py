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
from typing import Any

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
from app.services.quota import quota_mode, resume_free_payload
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


def resolve_invite_school(invite_code: str | None) -> str:
    """邀请码定校：前缀命中优先，历史无前缀邀请码归属默认学校。

    错误码区分「无效」（30012）与「已停用」（30013），便于前端提示。
    """
    candidate = (invite_code or "").strip().casefold()
    if not candidate:
        raise ApiError(30012)

    configured = {
        token.strip().casefold()
        for token in settings.beta_invite_codes.split(",")
        if token.strip()
    }
    disabled = {
        token.strip().casefold()
        for token in settings.beta_invite_codes_disabled.split(",")
        if token.strip()
    }
    if candidate not in configured:
        raise ApiError(30012)
    if candidate in disabled:
        raise ApiError(30013, "邀请码已停用，请使用学校最新发放的邀请码")

    prefixes = sorted(
        settings.school_invite_prefix_map.items(),
        key=lambda item: len(item[1]),
        reverse=True,
    )
    for code, prefix in prefixes:
        if prefix and candidate.startswith(prefix):
            return code
    # 历史通用邀请码：归入配置的默认学校（与存量账号一致）
    return settings.default_school


def normalise_student_id(raw: str, school_code: str) -> str:
    """按学校配置的规则校验学号，规则不写死在代码里。"""
    student_id = (raw or "").strip()
    pattern = settings.school_student_id_pattern_map.get(school_code)
    if not pattern or not re.fullmatch(pattern, student_id):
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
        school_code=user.school_code,
        entitlement_type=user.entitlement_type,
        quota_remaining=user.quota_remaining,
        # 免费窗口期简历额度展示口径；前端按 resume_quota_mode 决定是否显示“已消耗 N 次”
        resume_quota_mode=quota_mode(user),
        resume_free=resume_free_payload(user),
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
) -> str:
    """公测闸门：总开关 + 邀请码定校 + 总量/分校名额；返回邀请码归属学校。

    错误码互相独立：注册关闭 30010、邀请码无效 30012、邀请码停用 30013、
    总量满额 30011、本校满额 30014，不会混入账号或密码错误（30001/30004）。
    """
    if not settings.registration_open:
        raise ApiError(30010, "公测注册暂未开放，请留意后续通知")
    school = resolve_invite_school(invite_code)
    if settings.beta_seat_limit > 0:
        total = (await db.scalar(select(func.count()).select_from(User))) or 0
        if total >= settings.beta_seat_limit:
            raise ApiError(
                30011,
                f"公测名额已满（上限 {settings.beta_seat_limit} 人），请留意后续开放通知",
            )
    school_limit = settings.school_seat_limit_map.get(school, 0)
    if school_limit > 0:
        registered = (
            await db.scalar(
                select(func.count()).select_from(User).where(User.school_code == school)
            )
        ) or 0
        if registered >= school_limit:
            raise ApiError(
                30014,
                f"{school} 本校公测名额已满（上限 {school_limit} 人），"
                "其它学校名额不受影响",
            )
    return school


async def get_registration_status(db: AsyncSession) -> dict[str, Any]:
    """公开名额状态：只给聚合数字，不含任何用户信息。

    `seat_limit<=0` 表示不限量，此时 `seats_remaining` 为 null；
    名额已超发时（上限被调低）剩余量按 0 返回，不出现负数。
    """
    total = (await db.scalar(select(func.count()).select_from(User))) or 0
    limit = settings.beta_seat_limit
    remaining: int | None = max(limit - total, 0) if limit > 0 else None

    schools: list[dict[str, int | str | None]] = []
    for code in settings.school_code_list:
        school_limit = settings.school_seat_limit_map.get(code, 0)
        registered = (
            await db.scalar(
                select(func.count()).select_from(User).where(User.school_code == code)
            )
        ) or 0
        school_remaining: int | None = (
            max(school_limit - registered, 0) if school_limit > 0 else None
        )
        schools.append(
            {
                "school_code": code,
                "school_name": settings.school_name_map.get(code, code),
                "seat_limit": school_limit,
                "registered_users": int(registered),
                "seats_remaining": school_remaining,
                "invite_code_prefix": settings.school_invite_prefix_map.get(code, ""),
            }
        )

    return {
        "registration_open": settings.registration_open,
        "seat_limit": limit,
        "registered_users": total,
        "seats_remaining": remaining,
        "invite_code_required": True,
        # 默认学校用于历史无前缀邀请码，前端可用它解释「本校」归属
        "default_school_code": settings.default_school,
        "schools": schools,
    }


async def register(
    db: AsyncSession, payload: RegisterRequest, *, user_agent: str | None
) -> tuple[AuthUser, TokenPair]:
    school_code = await enforce_registration_gate(db, payload.invite_code)
    if payload.method == "student_id":
        return await _register_by_student_id(
            db, payload, user_agent=user_agent, school_code=school_code
        )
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
        school_code=school_code,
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
    db: AsyncSession,
    payload: RegisterRequest,
    *,
    user_agent: str | None,
    school_code: str,
) -> tuple[AuthUser, TokenPair]:
    """公测学号直注：绕过短信服务商；开关关闭时 fail-closed。"""
    if not settings.student_id_registration_enabled:
        raise ApiError(30006)

    student_id = normalise_student_id(payload.student_id or "", school_code)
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
        school_code=school_code,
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


async def _revoke_all_sessions(db: AsyncSession, user_id: str) -> int:
    result = await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    return result.rowcount or 0


async def _claim_rotation(
    db: AsyncSession,
    *,
    session_id: str,
    successor_jti: str,
    now: datetime,
) -> bool:
    """原子占位：只有仍未被轮换、也未被撤销的会话才能写入后继，返回是否抢占成功。

    `UPDATE ... WHERE rotated_at IS NULL AND revoked_at IS NULL` 在 SQLite / MySQL
    都是单条原子写：并发刷新时只有一个请求能拿到 rowcount=1，其余请求据此走
    宽限期复用分支，不会产生两条并行的刷新令牌链。改密并发撤销会话时，
    rowcount=0 会让刷新请求回退重查并拒绝，而不是复活出 `revoked_at=None` 的后继。
    `replaced_by` 的唯一索引是最终兜底。
    """
    result = await db.execute(
        update(UserSession)
        .where(
            UserSession.id == session_id,
            UserSession.rotated_at.is_(None),
            UserSession.revoked_at.is_(None),
        )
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
    # 改密等操作可能已把会话整链撤销：此时没有可用于复用的后继，直接拒绝
    if session.rotated_at is None or session.revoked_at is not None:
        raise ApiError(20004)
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
        # 竞争失败：另一请求已完成轮换，或改密并发撤销了会话。丢弃本地后继后重查。
        await db.rollback()
        rotated = await db.scalar(select(UserSession).where(UserSession.jti == jti))
        if (
            rotated is None
            or rotated.revoked_at is not None
            or rotated.rotated_at is None
        ):
            raise ApiError(20004)
        return await _refresh_rotated(db, rotated, user_id=user_id, now=now)

    await db.commit()
    # 提交后再复核一次：若改密事务在窗口内撤销了该会话，不能把令牌发出去
    revoked_at = await db.scalar(
        select(UserSession.revoked_at).where(UserSession.jti == successor.jti)
    )
    if revoked_at is not None:
        raise ApiError(20004)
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


async def change_password(
    db: AsyncSession,
    user: User,
    *,
    old_password: str,
    new_password: str,
    client_ip: str | None = None,
) -> dict:
    """修改密码：校验旧密码 → 强度 → 新旧不同，成功后吊销该用户全部会话。

    错误码：30017 原密码不正确；30018 新旧密码相同；30004 强度不达标；
    连续失败过多时复用登录锁定（429 / 20010），避免旧密码被在线爆破。
    """
    failure_key = f"pwchange:{user.id}|ip:{client_ip or 'unknown'}"
    locked_for = login_failures.locked_for(failure_key)
    if locked_for is not None:
        raise ApiError(20010, headers={"Retry-After": str(locked_for)})

    if not verify_password(old_password, user.password_hash):
        _record_login_failure(failure_key)
        raise ApiError(30017)
    login_failures.reset(failure_key)
    if new_password == old_password:
        raise ApiError(30018)
    validate_password_policy(new_password, user.student_id or user.phone or "")

    user.password_hash = hash_password(new_password)
    revoked = await _revoke_all_sessions(db, user.id)
    await db.commit()
    return {"changed": True, "revoked_sessions": revoked}
