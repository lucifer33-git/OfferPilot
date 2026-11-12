"""应用层与 `backend/ai/` 编排层的接线。

职责边界：
- 只负责把 app 层的用户配置 / 画像 / 岗位表翻译成 ai 层的事实模型；
- 不复制提示词、不直接发 HTTP，真实调用全部交给 `AIPipeline`；
- 任何配置或调用问题都返回「可读原因码」，由业务服务决定降级，不向前端透出堆栈。
"""

from __future__ import annotations

import logging
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.config import AISettings
from ai.pipeline import AIPipeline, GenerationOutcome
from ai.schemas import ProfileFacts, SkillHolding
from ai.user_config import UserModelConfig
from app.core.config import settings as app_settings
from app.core.errors import ApiError
from app.models import ProjectExperience, User
from app.services import ai_config as ai_config_service
from app.services.ai_job_market import DatabaseJobMarketSource
from app.services.profile import serialize_profile

logger = logging.getLogger("app.ai")

# app 层服务商名 -> ai 层预设名
_PROVIDER_TO_AI = {
    "deepseek": "deepseek",
    "dashscope": "qwen",
    "ollama": "ollama",
    "openai-compatible": "openai",
}

# 降级原因码 -> 可读文案（前端/报告只拿文案，不拿原始异常）
_REASON_TEXT: dict[str, str] = {
    "no_user_model_config": "未配置自有模型，已使用规则模板",
    "invalid_model_config": "模型配置不完整，已使用规则模板",
    "ai_config_decryption_failed": "已保存的密钥无法解密，请重新保存 AI 配置",
    "ai_config_feature_disabled": "服务端未启用 BYOK，已使用规则模板",
    "ai_config_invalid": "AI 配置不可用，已使用规则模板",
    "pipeline_error": "AI 编排调用失败，已使用规则模板",
    "prompt_too_long": "输入内容过长，已使用规则模板",
    "output_validation_failed": "模型输出格式校验失败，已使用规则模板",
    "output_truncated": "模型输出被长度截断，已使用规则模板",
    "llm_timeout": "模型响应超时，已使用规则模板",
    "llm_error": "模型调用失败，已使用规则模板",
    "usage_limit_exceeded": "AI 调用额度已达上限，已使用规则模板",
    "platform_budget_exceeded": "平台 AI 今日算力已用尽，已使用规则模板",
}


def describe_degrade_reason(reason: str | None) -> str | None:
    """把内部原因码（可能带 `:detail`）转成可读中文。"""
    if not reason:
        return None
    code = reason.split(":", 1)[0]
    if code in _REASON_TEXT:
        return _REASON_TEXT[code]
    if code.startswith("llm_"):
        return "模型调用失败（" + code[4:] + "），已使用规则模板"
    return "模型调用失败，已使用规则模板"


def _runtime_settings() -> AISettings:
    """ai 层参数复用 app 配置中的每日额度，避免两套限额口径打架。"""
    runtime = AISettings.from_env()
    overrides: dict[str, int] = {}
    if app_settings.ai_daily_call_limit > 0:
        overrides["max_calls_per_user_day"] = app_settings.ai_daily_call_limit
    if app_settings.ai_daily_token_limit > 0:
        overrides["max_tokens_per_user_day"] = app_settings.ai_daily_token_limit
    return replace(runtime, **overrides) if overrides else runtime


async def create_pipeline(
    db: AsyncSession,
    user_id: str,
    *,
    settings_override: AISettings | None = None,
) -> tuple[AIPipeline | None, str | None]:
    """按当前用户配置实例化编排器；返回 (pipeline, 可读原因码)。

    未配置 / 解密失败 / 缺少服务端加密密钥时返回 `None` + 原因码，
    由调用方决定是否展示降级提示；不会抛异常打断报告或规划生成。
    `settings_override` 供自由问答等场景收紧超时与重试，其余场景保持默认。
    """
    try:
        runtime = await ai_config_service.resolve_runtime_config(db, user_id)
    except ApiError as exc:
        reason = {
            60001: "ai_config_decryption_failed",
            60006: "ai_config_feature_disabled",
        }.get(exc.code, "ai_config_invalid")
        return None, reason

    if runtime is None:
        return None, "no_user_model_config"

    # 走平台统一算力时，先原子预占一次调用：独立短事务立即提交，
    # 不会在后续大模型调用期间占住 SQLite 写锁；生成失败也照常计数
    if runtime.get("source") == "platform":
        from app.services import platform_ai

        try:
            await platform_ai.reserve_call(user_id)
        except ApiError as exc:
            if exc.code == 60009:
                return None, "platform_budget_exceeded"
            if exc.code == 60005:
                return None, "usage_limit_exceeded"
            return None, "ai_config_invalid"

    provider = _PROVIDER_TO_AI.get(runtime["provider"], runtime["provider"])
    try:
        model_config = UserModelConfig(
            provider=provider,
            base_url=runtime["base_url"],
            model=runtime["model_name"],
            api_key=runtime["api_key"],
        )
    except (ValueError, TypeError):
        # 不记录密钥内容，只记录服务商与模型名，便于排障
        logger.warning(
            "用户模型配置不可用 provider=%s model=%s",
            runtime["provider"],
            runtime["model_name"],
        )
        return None, "invalid_model_config"

    return (
        AIPipeline(
            source=DatabaseJobMarketSource(db),
            settings=settings_override or _runtime_settings(),
            model_config=model_config,
        ),
        None,
    )


async def build_profile_facts(db: AsyncSession, user: User) -> ProfileFacts:
    """构造 ai 层画像事实：结构上不包含姓名、手机号、邮箱等 PII。"""
    profile = await serialize_profile(db, user)

    skills: list[SkillHolding] = []
    seen: set[str] = set()
    for item in profile["skills"]:
        name = str(item.get("name") or "").strip()
        if not name or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        level = item.get("level")
        if level not in {"BEGINNER", "INTERMEDIATE", "ADVANCED"}:
            level = "INTERMEDIATE"
        skills.append(SkillHolding(name=name[:64], level=level))
        if len(skills) >= 30:
            break

    projects = list(
        (
            await db.scalars(
                select(ProjectExperience)
                .where(ProjectExperience.user_id == user.id)
                .order_by(ProjectExperience.start_date.desc(), ProjectExperience.created_at.desc())
                .limit(5)
            )
        ).all()
    )
    highlights: list[str] = []
    for project in projects:
        for item in (project.highlights or [])[:2]:
            text = str(item).strip()
            if text:
                highlights.append(text[:300])
        if not project.highlights and project.description:
            highlights.append(f"{project.name}：{project.description}"[:300])
        if len(highlights) >= 5:
            break

    graduation_year = profile.get("graduation_year")
    if graduation_year is not None and not 1900 <= int(graduation_year) <= 2100:
        graduation_year = None

    target_titles = [
        str(item).strip()[:64]
        for item in (profile.get("target_job_titles") or [])
        if str(item).strip()
    ][:5]

    return ProfileFacts(
        major=(profile.get("major") or None),
        degree=(profile.get("degree") or None),
        city=(profile.get("city") or None),
        graduation_year=graduation_year,
        completeness=int(profile.get("profile_completeness") or 0),
        skills=skills,
        project_highlights=highlights[:5],
        target_job_titles=target_titles,
    )


def outcome_trace(outcome: GenerationOutcome) -> dict:
    """生成结果的追溯信息；只含模型标识、耗时与脱敏后的原因，不含提示词/密钥。"""
    call = outcome.call_log
    return {
        "source_tier": outcome.source_tier,
        "model": outcome.model_id,
        "degraded": outcome.degraded,
        "degrade_reason": outcome.degrade_reason,
        "degrade_reason_text": describe_degrade_reason(outcome.degrade_reason),
        "latency_ms": call.latency_ms,
        "prompt_version": call.prompt_version,
        "error_kind": call.error_kind,
        "injection_flags": list(call.injection_flags),
    }


def rule_trace(reason: str | None, model: str) -> dict:
    """未走 AI（未配置或配置不可用）时的降级追溯。"""
    return {
        "source_tier": "rule",
        "model": model,
        "degraded": False,
        "degrade_reason": reason,
        "degrade_reason_text": describe_degrade_reason(reason),
        "latency_ms": 0,
        "prompt_version": None,
        "error_kind": None,
        "injection_flags": [],
    }


async def record_usage_if_llm(
    db: AsyncSession, user_id: str, outcome: GenerationOutcome
) -> None:
    """只有真实调用了上游模型才回写用量；缓存命中不重复计费。"""
    if outcome.source_tier != "llm" or outcome.cached:
        return
    # 当前上游未统一返回 usage，按输出字符数粗略折算，仅用于展示
    tokens = max(1, outcome.call_log.output_chars // 2)
    await ai_config_service.record_ai_usage(db, user_id, tokens)


__all__ = [
    "build_profile_facts",
    "create_pipeline",
    "describe_degrade_reason",
    "outcome_trace",
    "record_usage_if_llm",
    "rule_trace",
]
