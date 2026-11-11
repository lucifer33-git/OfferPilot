"""BYOK 服务：保存 / 读取 / 连通性测试 / 用量统计。

安全边界：
- 明文密钥不落库、不返回、不进日志与异常信息；
- 所有查询按 user_id 隔离，A 的配置不会被 B 读取或复用；
- 连通性失败只返回可读原因（网络 / 401 / 模型不存在），不回传上游响应体。

与 `backend/ai/` 的衔接：
- 供应商默认端点优先读取 `ai.config.PROVIDER_PRESETS`，避免复制一份配置；
- 真正的模型调用留给 `backend/ai/` 的客户端；本模块只负责「按当前用户配置实例化」
  所需的解密与用量扣减。调用入口为 `resolve_runtime_config()`。
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx
from sqlalchemy import and_, case, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto
from app.core.config import settings
from app.core.errors import ApiError
from app.core.rate_limit import SlidingWindowLimiter
from app.core.ssrf import LOOPBACK_HOSTS, build_pinned_transport, resolve_public_target
from app.models import UserAIConfig
from app.schemas.ai import AIConfigTest, AIConfigUpsert
from app.utils.context import iso_now

# 进程内限流：写接口按用户限制（多实例部署需替换为 Redis，见 docs）
ai_config_write_limiter = SlidingWindowLimiter()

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
    """返回 (base_url, default_model, key_required)；优先使用 backend/ai 的预设。"""
    try:
        from ai.config import PROVIDER_PRESETS  # type: ignore[import-not-found]

        preset = PROVIDER_PRESETS.get(_PRESET_ALIAS.get(provider, provider))
        if preset is not None:
            return preset.base_url, preset.default_model, not preset.keyless
    except Exception:
        # backend/ai 尚未交付或不可导入时使用内置兜底；不阻断 BYOK
        pass
    return _FALLBACK_PRESETS[provider]


def _resolve_fields(
    provider: str,
    base_url: str | None,
    model_name: str | None,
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


def _allowed_http_hosts() -> set[str]:
    return {
        item.strip().lower()
        for item in (settings.ai_http_allowed_hosts or "").split(",")
        if item.strip()
    }


def _allowed_private_hosts(provider: str) -> set[str]:
    """本机/内网网关放行：显式环境变量 + ollama 预设的回环地址。"""
    hosts = set(settings.ai_private_host_set)
    if provider == "ollama":
        hosts |= set(LOOPBACK_HOSTS)
    return hosts


async def _probe(provider: str, base_url: str, model_name: str, api_key: str | None) -> None:
    """低 token 连通性测试；失败只返回可读原因。

    base_url 是用户可控输入，发请求前必须做 SSRF 校验并把连接固定到已校验 IP；
    不跟随重定向，错误信息不暴露内网解析结果。
    """
    _, _, key_required = _preset(provider)
    if key_required and not api_key:
        raise ApiError(60001, "请提供 API Key")

    target = await resolve_public_target(
        _chat_completions_url(base_url),
        allow_http_hosts=_allowed_http_hosts(),
        allow_private_hosts=_allowed_private_hosts(provider),
    )

    headers = {"Content-Type": "application/json", "Host": target.host_header}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(
            timeout=settings.ai_probe_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            transport=build_pinned_transport(target),
        ) as client:
            response = await client.post(
                target.url, json=payload, headers=headers
            )
    except httpx.TimeoutException as exc:
        raise ApiError(60002, "AI 服务响应超时，请检查 base_url 或网络") from exc
    except httpx.RequestError as exc:
        raise ApiError(60002, "AI 服务网络不可达，请检查 base_url 或网络") from exc

    if 300 <= response.status_code < 400:
        raise ApiError(60008, "该地址不被允许")

    if response.status_code in {401, 403}:
        raise ApiError(60003, "AI 密钥无效或没有访问权限")
    if response.status_code == 404:
        raise ApiError(60004, "AI 模型或接口路径不存在")
    if response.status_code >= 400:
        # 只读取结构化错误中的关键字，不回传原始响应体
        body: object = None
        try:
            body = response.json()
        except Exception:
            body = None
        error = body.get("error") if isinstance(body, dict) else None
        text = str(error).lower() if error else ""
        if "model" in text and ("not" in text or "exist" in text or "found" in text):
            raise ApiError(60004, "AI 模型不存在或当前账号无权访问")
        code = error.get("code") if isinstance(error, dict) else None
        reason = f"AI 服务返回错误（错误码 {code}）" if code else "AI 服务返回错误"
        raise ApiError(60001, reason)


def _to_payload(config: UserAIConfig | None) -> dict:
    """序列化配置；同时提供前端 camelCase 与后端 snake_case 两套字段名。

    密钥只回显后四位；若密文无法解密，显式标记 INVALID 与可读原因，不静默当成可用。
    """
    available = crypto.is_available()
    if config is None:
        return {
            "available": available,
            "configured": False,
            "provider": None,
            "base_url": None,
            "model_name": None,
            "key_hint": None,
            "status": None,
            "message": None,
            "usage": None,
            "updated_at": None,
            # 前端契约字段
            "baseUrl": None,
            "model": None,
            "apiKeyTail": None,
            "updatedAt": None,
        }

    status = config.status
    message: str | None = None
    if config.api_key_cipher and available:
        try:
            crypto.decrypt_secret(config.api_key_cipher)
        except ValueError:
            status = "INVALID"
            message = "已保存的密钥无法解密，请重新保存 AI 配置"

    updated_at = iso_now(config.updated_at)
    return {
        "available": available,
        "configured": True,
        "provider": config.provider,
        "base_url": config.base_url,
        "model_name": config.model_name,
        "key_hint": config.key_hint,
        "status": status,
        "message": message,
        "usage": {
            "call_count": config.call_count,
            "token_count": config.token_count,
            "daily_calls": config.daily_calls,
            "daily_tokens": config.daily_tokens,
            "daily_call_limit": settings.ai_daily_call_limit,
            "daily_token_limit": settings.ai_daily_token_limit,
        },
        "updated_at": updated_at,
        # 前端契约字段
        "baseUrl": config.base_url,
        "model": config.model_name,
        "apiKeyTail": config.key_hint,
        "updatedAt": updated_at,
    }


async def _get_row(db: AsyncSession, user_id: str) -> UserAIConfig | None:
    return await db.scalar(select(UserAIConfig).where(UserAIConfig.user_id == user_id))


async def get_config(db: AsyncSession, user_id: str) -> dict:
    return _to_payload(await _get_row(db, user_id))


async def test_config(
    db: AsyncSession, user_id: str, payload: AIConfigTest
) -> dict:
    base_url, model_name = _resolve_fields(
        payload.provider, payload.base_url, payload.model_name
    )
    api_key = payload.api_key
    if not api_key:
        existing = await _get_row(db, user_id)
        if (
            existing is not None
            and existing.provider == payload.provider
            and existing.api_key_cipher
        ):
            try:
                api_key = crypto.decrypt_secret(existing.api_key_cipher)
            except ValueError as exc:
                raise ApiError(60001, "已保存密钥无法解密，请重新保存配置") from exc
    if _preset(payload.provider)[2] and not api_key:
        raise ApiError(60001, "请提供 API Key")

    start = time.perf_counter()
    await _probe(payload.provider, base_url, model_name, api_key)
    latency_ms = int((time.perf_counter() - start) * 1000)
    return {
        "ok": True,
        "provider": payload.provider,
        "model_name": model_name,
        "base_url": base_url,
        # 前端契约字段：延迟与可用模型列表（当前只探测配置中的模型）
        "baseUrl": base_url,
        "model": model_name,
        "latencyMs": latency_ms,
        "models": [model_name],
    }


async def upsert_config(
    db: AsyncSession, user_id: str, payload: AIConfigUpsert
) -> dict:
    if not crypto.is_available():
        raise ApiError(60006)

    retry_after = ai_config_write_limiter.check(
        f"ai-config:{user_id}",
        limit=settings.ai_config_write_limit_per_hour,
        window_seconds=3600,
    )
    if retry_after is not None:
        raise ApiError(60007, headers={"Retry-After": str(retry_after)})

    base_url, model_name = _resolve_fields(
        payload.provider, payload.base_url, payload.model_name
    )
    existing = await _get_row(db, user_id)
    api_key = payload.api_key
    if not api_key and existing is not None and existing.api_key_cipher:
        try:
            api_key = crypto.decrypt_secret(existing.api_key_cipher)
        except ValueError as exc:
            raise ApiError(60001, "已保存密钥无法解密，请重新填写 API Key") from exc
    if _preset(payload.provider)[2] and not api_key:
        raise ApiError(60001, "请提供 API Key")

    # 保存前做一次真实连通性测试；失败不落库
    await _probe(payload.provider, base_url, model_name, api_key)

    cipher = crypto.encrypt_secret(api_key) if api_key else None
    hint = api_key[-4:] if api_key else None

    if existing is None:
        existing = UserAIConfig(
            user_id=user_id,
            provider=payload.provider,
            base_url=base_url,
            model_name=model_name,
            api_key_cipher=cipher,
            key_hint=hint,
            status="ACTIVE",
        )
        db.add(existing)
    else:
        existing.provider = payload.provider
        existing.base_url = base_url
        existing.model_name = model_name
        existing.api_key_cipher = cipher
        existing.key_hint = hint
        existing.status = "ACTIVE"

    await db.commit()
    await db.refresh(existing)
    return _to_payload(existing)


async def delete_config(db: AsyncSession, user_id: str) -> None:
    row = await _get_row(db, user_id)
    if row is not None:
        await db.delete(row)
        await db.commit()


async def resolve_runtime_config(db: AsyncSession, user_id: str) -> dict | None:
    """按「用户 BYOK → 平台算力 → 未配置」的优先级返回运行时参数。

    仅供 `backend/ai/` 调用；不要在接口层序列化返回值。
    用户密钥缺失 / 被停用时回落平台 key；两者都不可用返回 None（上层映射 100006）。
    密钥解密失败抛出可读 ApiError，由上层决定降级还是提示，避免静默当成可用。
    """
    row = await _get_row(db, user_id)
    if row is not None and row.status == "ACTIVE":
        if not crypto.is_available():
            raise ApiError(60006, "服务端未配置 AI_CONFIG_ENCRYPTION_KEY，无法读取用户密钥")
        api_key = None
        if row.api_key_cipher:
            try:
                api_key = crypto.decrypt_secret(row.api_key_cipher)
            except ValueError as exc:
                raise ApiError(60001, "已保存的密钥无法解密，请重新保存 AI 配置") from exc
        return {
            "provider": row.provider,
            "base_url": row.base_url,
            "model_name": row.model_name,
            "api_key": api_key,
            "source": "user",
        }

    # 用户未配置或配置被停用：回落平台统一算力；平台 DISABLED 视同未配置
    from app.services import platform_ai

    runtime = await platform_ai.resolve_runtime(db)
    if runtime is not None:
        return {**runtime, "source": "platform"}
    return None


async def _has_active_config(db: AsyncSession, user_id: str) -> bool:
    """当前用户是否存在可用的 BYOK 配置（用于用量记账归属）。"""
    row = await db.scalar(
        select(UserAIConfig.id).where(
            UserAIConfig.user_id == user_id,
            UserAIConfig.status == "ACTIVE",
        )
    )
    return row is not None


async def consume_ai_usage(db: AsyncSession, user_id: str, tokens: int = 0) -> None:
    """原子扣减当日调用/ token 用量；超限抛 60005。

    使用 CASE + 条件 UPDATE，不做「读-改-写」；MySQL / SQLite 均可执行。
    未配置 BYOK 的用户走平台算力，改为在平台用量账本上计数（全局预算超限抛 60009）。
    """
    if not await _has_active_config(db, user_id):
        from app.services import platform_ai

        await platform_ai.consume_usage(db, user_id, tokens)
        return
    if tokens < 0:
        tokens = 0
    today = datetime.now(UTC).date()
    call_limit = settings.ai_daily_call_limit
    token_limit = settings.ai_daily_token_limit

    same_day = UserAIConfig.daily_date == today
    new_calls = case((same_day, UserAIConfig.daily_calls + 1), else_=1)
    new_tokens = case((same_day, UserAIConfig.daily_tokens + tokens), else_=tokens)

    conditions = [
        UserAIConfig.user_id == user_id,
        UserAIConfig.status == "ACTIVE",
    ]
    # 当天已用满则拒绝；跨日则允许重置后再计数
    if call_limit > 0:
        same_day_ok = (
            and_(
                UserAIConfig.daily_calls < call_limit,
                UserAIConfig.daily_tokens + tokens <= token_limit,
            )
            if token_limit > 0
            else UserAIConfig.daily_calls < call_limit
        )
        conditions.append(
            or_(
                UserAIConfig.daily_date.is_(None),
                UserAIConfig.daily_date != today,
                same_day_ok,
            )
        )
    elif token_limit > 0:
        conditions.append(
            or_(
                UserAIConfig.daily_date.is_(None),
                UserAIConfig.daily_date != today,
                UserAIConfig.daily_tokens + tokens <= token_limit,
            )
        )

    result = await db.execute(
        update(UserAIConfig)
        .where(*conditions)
        .values(
            daily_date=today,
            daily_calls=new_calls,
            daily_tokens=new_tokens,
            call_count=UserAIConfig.call_count + 1,
            token_count=UserAIConfig.token_count + tokens,
        )
    )
    if result.rowcount == 0:
        await db.rollback()
        raise ApiError(60005)


async def record_ai_usage(db: AsyncSession, user_id: str, tokens: int = 0) -> None:
    """仅回写用量统计，不做限额拦截，也不自行提交（由调用方统一提交）。

    用于报告 / 学习规划真实调用成功后的用量展示；限额仍由 `AIPipeline` 与
    `consume_ai_usage` 负责，避免「生成已成功却因统计失败回滚」。
    未配置 BYOK 的用户走平台算力，用量记到平台账本。
    """
    if not await _has_active_config(db, user_id):
        from app.services import platform_ai

        await platform_ai.record_usage(db, user_id, tokens)
        return
    if tokens < 0:
        tokens = 0
    today = datetime.now(UTC).date()
    same_day = UserAIConfig.daily_date == today
    await db.execute(
        update(UserAIConfig)
        .where(UserAIConfig.user_id == user_id, UserAIConfig.status == "ACTIVE")
        .values(
            daily_date=today,
            daily_calls=case((same_day, UserAIConfig.daily_calls + 1), else_=1),
            daily_tokens=case(
                (same_day, UserAIConfig.daily_tokens + tokens), else_=tokens
            ),
            call_count=UserAIConfig.call_count + 1,
            token_count=UserAIConfig.token_count + tokens,
        )
    )


__all__ = [
    "ai_config_write_limiter",
    "consume_ai_usage",
    "delete_config",
    "get_config",
    "record_ai_usage",
    "resolve_runtime_config",
    "test_config",
    "upsert_config",
]
