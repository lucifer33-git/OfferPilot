"""站内 AI 助手服务：会话管理、提示词拼装、BYOK 调用与落库。

设计取舍：
- 走用户自己的 BYOK 配置（`ai_config.resolve_runtime_config`），未配置直接报错，
  不做模板降级，避免「看起来能用」的假回答；
- 历史只取最近 10 轮（≤20 条），并按字符预算裁剪，防止提示词无限增长；
- 知识库上下文来自站内已发布内容（智能体知识库 + 学习资源），总预算 2000 字符，
  `<knowledge>` 在系统提示词中标记为不可信参考数据；
- 用户输入先过现有审核规则：block 直接拒绝（80003），flag 仅记录日志；
- 失败轮次不落库（含额度扣减一起回滚），前端可安全重试。
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.config import AISettings
from ai.guard import mask_pii, neutralize_untrusted
from ai.pipeline import ChatOutcome
from ai.prompts import CHAT_PROMPT_VERSION, CHAT_SYSTEM
from ai.providers import ProviderError
from ai.quota import estimate_tokens
from app.core.errors import ApiError
from app.models import AgentKnowledgeEntry, AssistantMessage, AssistantSession, DimSkill
from app.schemas.assistant import AssistantMessageCreate
from app.services import agent_knowledge, ai_generation
from app.services import ai_config as ai_config_service
from app.services import learning as learning_service
from app.services.moderation import rule_moderate
from app.utils.context import iso_now, utcnow

logger = logging.getLogger("app.assistant")

MAX_MESSAGE_CHARS = 2000
HISTORY_ROUNDS = 10
HISTORY_LIMIT = HISTORY_ROUNDS * 2
KNOWLEDGE_CHAR_BUDGET = 2000
PROMPT_CHAR_BUDGET = 8000
CHAT_TIMEOUT_SECONDS = 25
ESTIMATED_REPLY_TOKENS = 300

# 原因码 → 新错误码：未配置模型与「配置不可用」必须区分，前者让用户去配置
_REASON_ERROR_CODES = {
    "no_user_model_config": 100006,
    "ai_config_decryption_failed": 100009,
    "ai_config_feature_disabled": 100009,
    "invalid_model_config": 100009,
    # 平台统一算力当日预算用尽：明确提示，不静默降级
    "platform_budget_exceeded": 60009,
    # 个人日调用/token 额度用尽：沿用 60005，不要落成「配置不可用」
    "usage_limit_exceeded": 60005,
}

_ASCII_TERM_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#.]{1,}")


def _chat_settings() -> AISettings:
    """自由问答收紧超时：单次 10s、最多 2 次尝试，配合 25s 外层硬超时。"""
    return replace(
        AISettings.from_env(),
        request_timeout_seconds=10.0,
        max_retries=1,
    )


def _map_provider_error(exc: ProviderError) -> ApiError:
    if exc.kind == "timeout":
        return ApiError(100003)
    if exc.kind == "auth_failed":
        return ApiError(60003)
    if exc.kind == "model_not_found":
        return ApiError(60004)
    if exc.kind == "no_user_model_config":
        return ApiError(100006)
    if exc.kind == "invalid_model_config":
        return ApiError(100009)
    return ApiError(100002)


def _message_payload(message: AssistantMessage) -> dict:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "model": message.model,
        "created_at": iso_now(message.created_at),
    }


def session_payload(session: AssistantSession) -> dict:
    return {
        "id": session.id,
        "title": session.title,
        "message_count": session.message_count,
        "created_at": iso_now(session.created_at),
        "updated_at": iso_now(session.updated_at),
    }


async def _resolve_session(
    db: AsyncSession, user_id: str, session_id: str | None, text: str
) -> AssistantSession:
    if session_id:
        session = await db.scalar(
            select(AssistantSession).where(
                AssistantSession.id == session_id,
                AssistantSession.user_id == user_id,
            )
        )
        if session is None:
            raise ApiError(100008)
        return session

    session = AssistantSession(
        user_id=user_id,
        title=text[:40],
        last_message_at=utcnow(),
    )
    db.add(session)
    await db.flush()
    return session


async def _history(db: AsyncSession, session_id: str) -> list[dict[str, str]]:
    rows = list(
        (
            await db.scalars(
                select(AssistantMessage)
                .where(AssistantMessage.session_id == session_id)
                .order_by(
                    AssistantMessage.created_at.desc(), AssistantMessage.id.desc()
                )
                .limit(HISTORY_LIMIT)
            )
        ).all()
    )
    rows.reverse()
    return [{"role": item.role, "content": item.content} for item in rows]


async def _learning_chunks(db: AsyncSession, message: str) -> list[str]:
    """从站内学习资源里挑与消息最相关的 2 条，标题/摘要截断后注入。"""
    lowered = message.casefold()
    terms: list[str] = []
    for name in await db.scalars(select(DimSkill.name)):
        if name and name.casefold() in lowered and name not in terms:
            terms.append(name)
    for token in _ASCII_TERM_RE.findall(message):
        if token not in terms:
            terms.append(token)

    chunks: list[str] = []
    seen: set[str] = set()
    for term in terms[:4]:
        if len(chunks) >= 2:
            break
        page = await learning_service.list_resources(
            db,
            category=None,
            tags=None,
            audience=None,
            difficulty=None,
            q=term,
            page=1,
            page_size=2,
        )
        for item in page["items"]:
            slug = str(item.get("id") or "")
            if slug in seen:
                continue
            seen.add(slug)
            summary = str(item.get("summary") or "")[:200]
            cleaned = neutralize_untrusted(summary, max_chars=200).text
            chunks.append(f"[学习资源] {item.get('title')}：{cleaned}")
            if len(chunks) >= 2:
                break
    return chunks


async def _build_system_prompt(db: AsyncSession, message: str) -> tuple[str, int]:
    chunks: list[str] = []
    entries = await agent_knowledge.search_knowledge(db, message, limit=3)
    if not entries:
        # 未命中时至少带一条站内使用说明，避免回答完全脱离站内事实
        entries = list(
            (
                await db.scalars(
                    select(AgentKnowledgeEntry)
                    .where(
                        AgentKnowledgeEntry.status == "ACTIVE",
                        AgentKnowledgeEntry.category == "PRODUCT",
                    )
                    .order_by(AgentKnowledgeEntry.slug)
                    .limit(1)
                )
            ).all()
        )
    for entry in entries:
        # 知识库正文可能来自外部抓取，按不可信数据清洗后再注入
        content = neutralize_untrusted(entry.content, max_chars=400).text
        chunks.append(f"[站内说明] {entry.title}：{content}")
    chunks.extend(await _learning_chunks(db, message))

    knowledge = "\n".join(chunks)[:KNOWLEDGE_CHAR_BUDGET]
    if not knowledge:
        return CHAT_SYSTEM, 0
    return f"{CHAT_SYSTEM}\n\n<knowledge>\n{knowledge}\n</knowledge>", len(chunks)


def _fit_history(
    history: list[dict[str, str]], system_prompt: str, message: str
) -> list[dict[str, str]]:
    """按总字符预算从最旧开始丢弃历史，至少保留最近一轮。"""
    budget = PROMPT_CHAR_BUDGET - len(system_prompt) - len(message) - 20
    while history and sum(len(item["content"]) for item in history) > budget:
        history.pop(0)
    return history


async def send_message(
    db: AsyncSession, user_id: str, payload: AssistantMessageCreate
) -> dict:
    text = (payload.message or "").strip()
    if not text:
        raise ApiError(10001, "消息不能为空")
    if len(text) > MAX_MESSAGE_CHARS:
        raise ApiError(100007)

    verdict = rule_moderate(text)
    if verdict.decision == "block":
        raise ApiError(80003, verdict.reason_text)
    if verdict.decision == "flag":
        # 不阻断提问，只留痕便于后续审计
        logger.info(
            "assistant 输入被标记 user_id=%s rule=%s categories=%s",
            user_id,
            verdict.reason_code,
            list(verdict.categories),
        )

    session = await _resolve_session(db, user_id, payload.session_id, text)
    system_prompt, knowledge_chunks = await _build_system_prompt(db, text)
    history = _fit_history(await _history(db, session.id), system_prompt, text)
    prompt_text, pii_hit = mask_pii(text)
    if pii_hit:
        logger.info("assistant 输入命中 PII user_id=%s，已在提示词中脱敏", user_id)

    pipeline, reason = await ai_generation.create_pipeline(
        db, user_id, settings_override=_chat_settings()
    )
    if pipeline is None:
        code = _REASON_ERROR_CODES.get(reason or "", 100009)
        raise ApiError(code)

    prompt_chars = (
        len(system_prompt)
        + sum(len(item["content"]) for item in history)
        + len(prompt_text)
    )
    input_tokens = max(
        1,
        estimate_tokens(system_prompt)
        + estimate_tokens(prompt_text)
        + sum(estimate_tokens(item["content"]) for item in history),
    )
    await ai_config_service.consume_ai_usage(
        db, user_id, input_tokens + ESTIMATED_REPLY_TOKENS
    )

    try:
        outcome: ChatOutcome = await asyncio.wait_for(
            asyncio.to_thread(
                pipeline.chat,
                history=[
                    *(
                        {"role": item["role"], "content": mask_pii(item["content"])[0]}
                        for item in history
                    ),
                    {"role": "user", "content": prompt_text},
                ],
                system_prompt=system_prompt,
                prompt_version=CHAT_PROMPT_VERSION,
            ),
            timeout=CHAT_TIMEOUT_SECONDS,
        )
    except TimeoutError:
        # 超时与额度扣减一起回滚，避免「没拿到回答却计费」
        await db.rollback()
        raise ApiError(100003) from None
    except ProviderError as exc:
        await db.rollback()
        raise _map_provider_error(exc) from exc

    now = utcnow()
    user_message = AssistantMessage(
        session_id=session.id,
        role="user",
        content=text,
    )
    reply = AssistantMessage(
        session_id=session.id,
        role="assistant",
        content=outcome.text,
        model=outcome.model_id,
        prompt_tokens=input_tokens,
        completion_tokens=max(1, outcome.output_chars // 2),
    )
    session.last_message_at = now
    session.message_count = (session.message_count or 0) + 2
    if not session.title:
        session.title = text[:40]
    db.add(user_message)
    db.add(reply)
    await db.commit()
    await db.refresh(user_message)
    await db.refresh(reply)

    return {
        "session_id": session.id,
        "user_message": _message_payload(user_message),
        "reply": _message_payload(reply),
        "model": outcome.model_id,
        "context": {
            "history_messages": len(history),
            "knowledge_chunks": knowledge_chunks,
            "prompt_chars": prompt_chars,
        },
        "usage": {
            "input_tokens_est": input_tokens,
            "output_tokens": max(1, outcome.output_chars // 2),
        },
    }


async def list_messages(
    db: AsyncSession, user_id: str, session_id: str, limit: int
) -> dict:
    session = await db.scalar(
        select(AssistantSession).where(
            AssistantSession.id == session_id,
            AssistantSession.user_id == user_id,
        )
    )
    if session is None:
        raise ApiError(100008)

    rows = list(
        (
            await db.scalars(
                select(AssistantMessage)
                .where(AssistantMessage.session_id == session_id)
                .order_by(
                    AssistantMessage.created_at.desc(), AssistantMessage.id.desc()
                )
                .limit(limit)
            )
        ).all()
    )
    rows.reverse()
    return {
        "session": session_payload(session),
        "messages": [_message_payload(item) for item in rows],
    }
