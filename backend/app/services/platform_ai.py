"""平台级 AI 算力服务：超管配置学校网关 key，用户未配置 BYOK 时回落使用。

边界与约束：
- 明文密钥不落库、不返回、不进日志；只回显后四位；
- `base_url` 是超管输入，保存时做「协议 + 主机白名单」校验，真实探测时再做完整
  SSRF 校验（解析私网 / 回环 / 元数据地址即拒绝，连接固定到已校验 IP）；
- 调用优先级：用户自带可用 key → 平台 key → 未配置（100006）；
- 平台 key 标记 `DISABLED` 时视同未配置；
- 全局日预算超限时，在发请求前快速失败（60009），不消耗上游额度。
"""

from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime, timedelta, timezone, tzinfo
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto
from app.core.config import settings
from app.core.errors import ApiError
from app.core.ssrf import (
    LOOPBACK_HOSTS,
    PinnedTarget,
    build_pinned_transport,
    resolve_public_target,
)
from app.db.session import session_scope
from app.models import (
    PLATFORM_AI_SCOPE,
    PlatformAIConfig,
    PlatformAIConfigAudit,
    PlatformAIUsage,
    User,
)
from app.schemas.platform_ai import PlatformAIConfigUpdate
from app.utils.context import iso_now
from app.utils.masking import mask_student_id

logger = logging.getLogger("app.platform_ai")

# 「今日」按用户感知的北京时间切日；精简镜像/Windows 可能缺 tzdata，
# 中国无夏令时，退化为固定 +08:00 与 ZoneInfo 等价
try:
    _USAGE_TZ: tzinfo = ZoneInfo("Asia/Shanghai")
except ZoneInfoNotFoundError:  # pragma: no cover - 依赖运行环境
    _USAGE_TZ = timezone(timedelta(hours=8))

_FALLBACK_PRESETS: dict[str, tuple[str, str, bool]] = {
    # provider -> (base_url, default_model, key_required)
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-chat", True),
    "dashscope": (
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "qwen-plus",
        True,
    ),
    "ollama": ("http://127.0.0.1:11434/v1", "qwen2.5:7b", False),
    "openai-compatible": ("", "", True),
}

_PRESET_ALIAS = {
    "deepseek": "deepseek",
    "dashscope": "qwen",
    "ollama": "ollama",
    "openai-compatible": "openai",
}


def _preset(provider: str) -> tuple[str, str, bool]:
    """返回 (base_url, default_model, key_required)；优先复用 ai 层预设。"""
    try:
        from ai.config import PROVIDER_PRESETS  # type: ignore[import-not-found]

        preset = PROVIDER_PRESETS.get(_PRESET_ALIAS.get(provider, provider))
        if preset is not None:
            return preset.base_url, preset.default_model, not preset.keyless
    except Exception:  # noqa: BLE001 backend/ai 不可导入时使用内置兜底
        pass
    return _FALLBACK_PRESETS[provider]


def _preset_host(provider: str) -> str:
    base_url, _, _ = _preset(provider)
    return (urlsplit(base_url).hostname or "").lower()


def _resolve_fields(
    provider: str, base_url: str | None, model_name: str | None
) -> tuple[str, str]:
    default_base, default_model, _ = _preset(provider)
    resolved_base = (base_url or default_base).rstrip("/")
    resolved_model = model_name or default_model
    if not resolved_base:
        raise ApiError(60001, "请提供 base_url")
    if not resolved_model:
        raise ApiError(60001, "请提供 model_name")
    return resolved_base, resolved_model


def _chat_completions_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def _private_hosts(provider: str | None) -> set[str]:
    """本机/内网放行名单：显式环境变量 + ollama 预设的回环地址。"""
    hosts = set(settings.ai_private_host_set)
    if provider == "ollama":
        hosts |= set(LOOPBACK_HOSTS)
    return hosts


def _validate_base_url(base_url: str, provider: str) -> None:
    """保存期的主机白名单校验（完整 SSRF 校验在真实探测/调用时执行）。"""
    try:
        parsed = urlsplit(base_url)
        port = parsed.port
    except ValueError as exc:
        raise ApiError(60008, "平台 AI 地址格式不合法") from exc
    if parsed.scheme not in {"http", "https"}:
        raise ApiError(60008, "平台 AI 地址仅支持 http / https")
    host = (parsed.hostname or "").lower()
    invalid = (
        not host
        or bool(parsed.username)
        or bool(parsed.password)
        or (port is not None and not 1 <= port <= 65535)
    )
    if invalid:
        raise ApiError(60008)
    extra_hosts = settings.platform_ai_allowed_host_set
    private_hosts = _private_hosts(provider)
    allowed = set(extra_hosts) | {_preset_host(provider)} | private_hosts
    if host not in allowed:
        raise ApiError(60008, "该平台 AI 地址不在域名白名单内")
    # 平台密钥默认只允许 https；http 必须显式写进白名单或内网放行名单
    if parsed.scheme == "http" and host not in extra_hosts and host not in private_hosts:
        raise ApiError(60008, "平台 AI 密钥仅允许使用 https 地址")


def _to_payload(config: PlatformAIConfig | None) -> dict:
    """序列化配置：密钥只回显后四位，永不返回明文或密文。"""
    available = crypto.is_available()
    if config is None:
        return {
            "available": available,
            "configured": False,
            "provider": None,
            "base_url": None,
            "model_name": None,
            "key_hint": None,
            "has_key": False,
            "status": None,
            "updated_at": None,
            "updated_by_student_id": None,
        }
    return {
        "available": available,
        "configured": True,
        "provider": config.provider,
        "base_url": config.base_url,
        "model_name": config.model_name,
        "key_hint": config.key_hint,
        "has_key": bool(config.api_key_cipher),
        "status": config.status,
        "updated_at": iso_now(config.updated_at),
        "updated_by_student_id": config.updated_by_student_id,
    }


async def _get_row(db: AsyncSession) -> PlatformAIConfig | None:
    return await db.scalar(
        select(PlatformAIConfig).where(PlatformAIConfig.scope == PLATFORM_AI_SCOPE)
    )


async def get_config(db: AsyncSession) -> dict:
    return _to_payload(await _get_row(db))


async def upsert_config(
    db: AsyncSession,
    *,
    actor: User,
    payload: PlatformAIConfigUpdate,
    source_ip: str | None,
) -> dict:
    """局部更新：传了才覆盖；密钥仅在有值时重新加密写入。"""
    if not crypto.is_available():
        raise ApiError(60006)

    row = await _get_row(db)
    provider = payload.provider or (row.provider if row else None) or "deepseek"
    provider_changed = row is not None and row.provider != provider

    if payload.base_url is not None:
        base_url: str | None = payload.base_url.strip()
    elif row is not None and not provider_changed:
        base_url = row.base_url
    else:
        base_url = None

    if payload.model_name is not None:
        model_name: str | None = payload.model_name.strip()
    elif row is not None and not provider_changed:
        model_name = row.model_name
    else:
        model_name = None

    base_url, model_name = _resolve_fields(provider, base_url, model_name)
    _validate_base_url(base_url, provider)

    status = payload.status or (row.status if row else "ACTIVE")
    new_key = (payload.api_key or "").strip()

    # 换服务商 / 换接口地址时旧密钥不能继续沿用：否则会把 A 厂 key 发到 B 厂
    target_changed = row is not None and (
        row.provider != provider or (row.base_url or "") != (base_url or "")
    )
    if target_changed and not new_key and _preset(provider)[2] and row.api_key_cipher:
        raise ApiError(60001, "更换服务商或接口地址后必须重新填写 API Key")

    cipher = row.api_key_cipher if row else None
    hint = row.key_hint if row else None
    if new_key:
        cipher = crypto.encrypt_secret(new_key)
        # 过短的 key 取后四位等于回显明文，统一置空
        hint = new_key[-4:] if len(new_key) > 8 else ""
    if status == "ACTIVE" and _preset(provider)[2] and not cipher:
        raise ApiError(60001, "启用平台 AI 前请先填写 API Key")

    actor_student_id = mask_student_id(actor.student_id)
    changed: list[str] = []

    if row is None:
        row = PlatformAIConfig(
            scope=PLATFORM_AI_SCOPE,
            provider=provider,
            base_url=base_url,
            model_name=model_name,
            api_key_cipher=cipher,
            key_hint=hint,
            status=status,
            updated_by=actor.id,
            updated_by_student_id=actor_student_id,
        )
        db.add(row)
        changed = ["provider", "base_url", "model_name", "status"]
        if new_key:
            changed.append("api_key")
    else:
        if row.provider != provider:
            changed.append("provider")
            row.provider = provider
        if row.base_url != base_url:
            changed.append("base_url")
            row.base_url = base_url
        if row.model_name != model_name:
            changed.append("model_name")
            row.model_name = model_name
        if row.status != status:
            changed.append("status")
            row.status = status
        if new_key:
            changed.append("api_key")
            row.api_key_cipher = cipher
            row.key_hint = hint
        row.updated_by = actor.id
        row.updated_by_student_id = actor_student_id

    if changed:
        db.add(
            PlatformAIConfigAudit(
                actor_id=actor.id,
                actor_student_id=actor_student_id,
                action="UPDATE",
                # 只记录字段名，绝不记录密钥值
                changed_fields=json.dumps(changed, ensure_ascii=False),
                source_ip=source_ip,
            )
        )
    await db.commit()
    await db.refresh(row)
    return _to_payload(row)


def _decrypt_key(row: PlatformAIConfig) -> str | None:
    if not row.api_key_cipher:
        return None
    try:
        return crypto.decrypt_secret(row.api_key_cipher)
    except ValueError as exc:
        raise ApiError(60001, "平台密钥无法解密，请重新保存") from exc


async def resolve_runtime(db: AsyncSession) -> dict | None:
    """返回平台运行时参数；`DISABLED` / 无密钥时视同未配置（返回 None）。"""
    row = await _get_row(db)
    if row is None or row.status != "ACTIVE":
        return None
    if not crypto.is_available():
        raise ApiError(60006, "服务端未配置 AI_CONFIG_ENCRYPTION_KEY，无法读取平台密钥")
    api_key = _decrypt_key(row)
    if _preset(row.provider)[2] and not api_key:
        return None
    return {
        "provider": row.provider,
        "base_url": row.base_url,
        "model_name": row.model_name,
        "api_key": api_key,
    }


async def _probe_target(
    target: PinnedTarget,
    *,
    headers: dict[str, str],
    payload: dict,
    timeout: float,
) -> int:
    """发一次最小请求，只返回上游 HTTP 状态码（不读取响应体）。"""
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        transport=build_pinned_transport(target),
    ) as client:
        response = await client.post(target.url, json=payload, headers=headers)
        return response.status_code


async def probe(db: AsyncSession) -> dict:
    """用已存配置做连通性测试：只回耗时、上游状态与是否成功。"""
    row = await _get_row(db)
    if row is None or not row.api_key_cipher:
        raise ApiError(60001, "平台尚未配置 AI 密钥")
    if not crypto.is_available():
        raise ApiError(60006)
    api_key = _decrypt_key(row)

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": row.model_name,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
        "stream": False,
    }

    start = time.perf_counter()
    error_kind: str | None = None
    upstream_status: int | None = None
    try:
        target = await resolve_public_target(
            _chat_completions_url(row.base_url),
            allow_http_hosts=set(settings.platform_ai_allowed_host_set),
            allow_private_hosts=_private_hosts(row.provider),
        )
        headers["Host"] = target.host_header
        upstream_status = await _probe_target(
            target,
            headers=headers,
            payload=payload,
            timeout=settings.ai_probe_timeout_seconds,
        )
    except httpx.TimeoutException:
        error_kind = "timeout"
    except httpx.RequestError:
        error_kind = "network"
    except ApiError as exc:
        # 只归类，不回显解析细节与上游原文
        error_kind = "blocked" if exc.code == 60008 else "unavailable"

    latency_ms = int((time.perf_counter() - start) * 1000)
    ok = upstream_status is not None and 200 <= upstream_status < 300
    if not ok and error_kind is None:
        error_kind = "upstream_error"
    return {
        "ok": ok,
        "provider": row.provider,
        "model_name": row.model_name,
        "latency_ms": latency_ms,
        "upstream_status": upstream_status,
        "error_kind": None if ok else error_kind,
    }


# ---------------------------------------------------------------- 用量与预算


def _today() -> date:
    """按用户感知时区（Asia/Shanghai）切日；用 UTC 会在 0–8 点算错「今日」。"""
    return datetime.now(_USAGE_TZ).date()


async def _totals(db: AsyncSession, day: date | None) -> tuple[int, int]:
    """返回 (调用次数, token 总量)；`day=None` 表示累计。"""
    stmt = select(
        func.coalesce(func.sum(PlatformAIUsage.call_count), 0),
        func.coalesce(func.sum(PlatformAIUsage.token_count), 0),
    )
    if day is not None:
        stmt = stmt.where(PlatformAIUsage.usage_date == day)
    calls, tokens = (await db.execute(stmt)).one()
    return int(calls or 0), int(tokens or 0)


async def ensure_budget(db: AsyncSession) -> None:
    """只读检查全局日预算，超限抛 60009（在发请求前快速失败）。"""
    call_limit = settings.platform_ai_daily_call_limit
    token_limit = settings.platform_ai_daily_token_limit
    if call_limit <= 0 and token_limit <= 0:
        return
    calls, tokens = await _totals(db, _today())
    if call_limit > 0 and calls >= call_limit:
        raise ApiError(60009, "平台 AI 今日调用次数已用尽，请明日再试或配置个人密钥")
    if token_limit > 0 and tokens >= token_limit:
        raise ApiError(60009, "平台 AI 今日 token 预算已用尽，请明日再试或配置个人密钥")


async def _add_usage(
    db: AsyncSession, user_id: str, *, calls: int = 0, tokens: int = 0
) -> tuple[int, int]:
    """按「用户 + 今日」累加调用/ token；返回累加后的 (当日调用数, 当日 token 数)。"""
    today = _today()
    values = {
        "call_count": PlatformAIUsage.call_count + calls,
        "token_count": PlatformAIUsage.token_count + tokens,
    }
    where_user_day = (
        PlatformAIUsage.user_id == user_id,
        PlatformAIUsage.usage_date == today,
    )
    result = await db.execute(
        update(PlatformAIUsage).where(*where_user_day).values(**values)
    )
    if not result.rowcount:
        try:
            # 用 savepoint 包住首次插入：并发同日首调用时只回滚这一条，不影响外层事务
            async with db.begin_nested():
                db.add(
                    PlatformAIUsage(
                        user_id=user_id,
                        usage_date=today,
                        call_count=calls,
                        token_count=tokens,
                    )
                )
                await db.flush()
        except IntegrityError:
            await db.execute(
                update(PlatformAIUsage).where(*where_user_day).values(**values)
            )
    row = (
        await db.execute(
            select(PlatformAIUsage.call_count, PlatformAIUsage.token_count).where(
                *where_user_day
            )
        )
    ).one()
    return int(row[0] or 0), int(row[1] or 0)


async def reserve_call(user_id: str) -> None:
    """发请求前原子预占一次调用：全局预算 + 单用户日调用上限。

    条件更新由数据库保证原子性（`call_count < limit` 不满足时 rowcount=0），
    避免并发请求都通过只读检查。超限抛 60005 / 60009。

    使用独立短会话并**立即提交**：SQLite（WAL 单写者）下写事务不会跨越大模型
    调用；即使后续生成失败或请求事务回滚，本次调用也照常计数。
    """
    async with session_scope() as db:
        await ensure_budget(db)
        today = _today()
        user_limit = settings.ai_daily_call_limit
        where_user_day = (
            PlatformAIUsage.user_id == user_id,
            PlatformAIUsage.usage_date == today,
        )

        stmt = update(PlatformAIUsage).where(*where_user_day)
        if user_limit > 0:
            stmt = stmt.where(PlatformAIUsage.call_count < user_limit)
        result = await db.execute(stmt.values(call_count=PlatformAIUsage.call_count + 1))
        if not result.rowcount:
            exists = await db.scalar(select(PlatformAIUsage.id).where(*where_user_day))
            if exists is not None:
                raise ApiError(60005)
            # 首日首调用：插入一行（并发冲突由 savepoint + 重试处理）
            await _add_usage(db, user_id, calls=1)

        # 预占后只拦「并发越界」：等于上限是合法占用的最后一次，不能误伤
        global_call_limit = settings.platform_ai_daily_call_limit
        global_token_limit = settings.platform_ai_daily_token_limit
        if global_call_limit > 0 or global_token_limit > 0:
            calls, tokens = await _totals(db, today)
            over_calls = global_call_limit > 0 and calls > global_call_limit
            over_tokens = global_token_limit > 0 and tokens >= global_token_limit
            if over_calls or over_tokens:
                # 未提交即回滚，本次不计数，也不会把额度泄露给并发请求
                raise ApiError(60009)

        await db.commit()


async def consume_usage(db: AsyncSession, user_id: str, tokens: int = 0) -> None:
    """请求完成后补记 token 并校验限额：单用户 60005，全局预算 60009。

    调用次数已在 `reserve_call` 预占；这里只补 token，避免重复计数。
    """
    tokens = max(0, tokens)
    if tokens:
        _, daily_tokens = await _add_usage(db, user_id, tokens=tokens)
        token_limit = settings.ai_daily_token_limit
        if token_limit > 0 and daily_tokens > token_limit:
            await db.rollback()
            raise ApiError(60005)

    await ensure_budget(db)


async def record_usage(db: AsyncSession, user_id: str, tokens: int = 0) -> None:
    """只补记 token（调用次数已在请求前预占），不拦截、不提交。"""
    await _add_usage(db, user_id, tokens=max(0, tokens))


async def usage_summary(db: AsyncSession, top_n: int = 10) -> dict:
    """全局累计、当日用量与按用户聚合的 Top N（当日调用次数倒序）。"""
    today = _today()
    total_calls, total_tokens = await _totals(db, None)
    today_calls, today_tokens = await _totals(db, today)

    rows = (
        await db.execute(
            select(
                PlatformAIUsage.user_id,
                func.sum(PlatformAIUsage.call_count),
                func.sum(PlatformAIUsage.token_count),
            )
            .where(PlatformAIUsage.usage_date == today)
            .group_by(PlatformAIUsage.user_id)
            .order_by(func.sum(PlatformAIUsage.call_count).desc())
            .limit(top_n)
        )
    ).all()

    users: dict[str, User] = {}
    if rows:
        user_ids = [str(item[0]) for item in rows]
        fetched = await db.scalars(select(User).where(User.id.in_(user_ids)))
        users = {user.id: user for user in fetched}

    top_users = [
        {
            "user_id": str(user_id),
            "student_id": mask_student_id(
                users[user_id].student_id if user_id in users else None
            ),
            "call_count": int(calls or 0),
            "token_count": int(tokens or 0),
        }
        for user_id, calls, tokens in rows
    ]
    return {
        "global": {"call_count": total_calls, "token_count": total_tokens},
        "today": {
            "date": today.isoformat(),
            "call_count": today_calls,
            "token_count": today_tokens,
        },
        "limits": {
            "daily_call_limit": settings.platform_ai_daily_call_limit,
            "daily_token_limit": settings.platform_ai_daily_token_limit,
            "user_daily_call_limit": settings.ai_daily_call_limit,
            "user_daily_token_limit": settings.ai_daily_token_limit,
        },
        "top_users": top_users,
    }


__all__ = [
    "consume_usage",
    "ensure_budget",
    "get_config",
    "probe",
    "record_usage",
    "reserve_call",
    "resolve_runtime",
    "upsert_config",
    "usage_summary",
]
