"""社区内容隐式审核：优先 BYOK 模型，失败降级为本地规则。

安全与稳定性约定：
- 审核在写入帖子 / 评论之前执行；block 直接拒绝，flag 仍写入但置为待审核，allow 正常发布；
- 模型不可用、超时、未配置 key、输出格式错误一律走规则，绝不因审核故障阻断正常发帖；
- 审核记录独立提交，确保 block 的内容不落库也能留痕；
- 日志与留痕只写脱敏摘要 / 哈希，不写完整原文与密钥。
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.guard import mask_pii
from app.models import ModerationAction, ModerationRecord, User
from app.services import ai_generation
from app.utils.context import iso_now

logger = logging.getLogger("app.moderation")

_PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_STUDENT_ID_RE = re.compile(r"(?<!\d)20\d{8}(?!\d)")
_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)

_BLOCK_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "FRAUD",
        "疑似诈骗 / 刷单 / 代写代考内容",
        re.compile(r"刷单|返利|博彩|赌博|代考|代写论文|跑分|洗钱"),
    ),
    ("ABUSE", "包含辱骂或人身威胁", re.compile(r"傻逼|操你|去死|弄死|杀了你|死全家")),
    ("SEXUAL", "包含色情或低俗交易内容", re.compile(r"裸聊|约炮|色情|嫖娼")),
    ("ILLEGAL", "疑似违法交易内容", re.compile(r"毒品|枪支|办证|发票代开")),
)

_FLAG_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "AD",
        "疑似广告或引流",
        re.compile(r"加微信|加\s*V|加v|私聊我|扫码|进群|QQ群|联系方式|付费内推|内推收费|兼职日结"),
    ),
)


@dataclass(frozen=True)
class ModerationVerdict:
    decision: str
    reason_code: str
    reason_text: str
    categories: tuple[str, ...] = ()


@dataclass(frozen=True)
class ModerationOutcome:
    content_id: str
    content_type: str
    decision: str
    reason_code: str
    reason_text: str
    source: str
    model: str | None
    latency_ms: int
    error_kind: str | None


def _mask_excerpt(text: str, limit: int = 200) -> str:
    """脱敏 + 压缩空白 + 截断，用于审核留痕摘要。"""
    masked, _ = mask_pii(text)
    masked = _STUDENT_ID_RE.sub("**********", masked)
    collapsed = re.sub(r"\s+", " ", masked).strip()
    return collapsed[:limit]


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def rule_moderate(content: str) -> ModerationVerdict:
    """本地规则审核：明确的违规 block，隐私 / 广告 / 外链 flag，其余 allow。"""
    text = (content or "").strip()
    if len(text) < 2:
        return ModerationVerdict("block", "RULE_EMPTY", "内容为空或过短")

    for code, reason, pattern in _BLOCK_RULES:
        if pattern.search(text):
            return ModerationVerdict("block", code, reason, (code.lower(),))

    if _PHONE_RE.search(text) or _EMAIL_RE.search(text) or _ID_CARD_RE.search(text):
        return ModerationVerdict("flag", "RULE_PII", "包含手机号、邮箱或身份证号", ("pii",))
    if _STUDENT_ID_RE.search(text):
        return ModerationVerdict("flag", "RULE_PII", "包含疑似证件号/编号的个人信息", ("pii",))
    if len(_URL_RE.findall(text)) > 2:
        return ModerationVerdict("flag", "RULE_LINK", "外链数量过多", ("link",))

    for code, reason, pattern in _FLAG_RULES:
        if pattern.search(text):
            return ModerationVerdict("flag", code, reason, ("ad",))

    return ModerationVerdict("allow", "OK", "符合社区规范")


async def moderate_text(
    db: AsyncSession,
    user: User,
    *,
    content: str,
    content_type: str,
    content_id: str,
) -> ModerationOutcome:
    """审核一段待写入内容，并写入审核留痕（独立提交，保证 block 也可追溯）。"""
    rule = rule_moderate(content)
    verdict = rule
    source = "rule"
    model: str | None = None
    latency_ms = 0
    error_kind: str | None = None

    try:
        pipeline, _reason = await ai_generation.create_pipeline(db, user.id)
    except Exception:  # noqa: BLE001 配置异常也必须降级到规则，不能卡住发帖
        logger.exception("审核模型初始化异常 user_id=%s", user.id)
        pipeline = None
        error_kind = "llm_error"

    if pipeline is not None:
        try:
            outcome = await pipeline.moderate(
                content=content,
                content_type=content_type,
                user_id=user.id,
            )
        except Exception:
            logger.exception("审核模型调用异常 user_id=%s", user.id)
            outcome = None
        if outcome is not None and outcome.source_tier == "llm":
            verdict = ModerationVerdict(
                decision=outcome.content.decision,
                reason_code=outcome.content.reason_code or "OK",
                reason_text=outcome.content.reason or "模型审核完成",
                categories=tuple(outcome.content.categories),
            )
            source = "llm"
            model = outcome.model_id
            latency_ms = outcome.call_log.latency_ms
            await ai_generation.record_usage_if_llm(db, user.id, outcome)
        elif outcome is not None:
            # 降级原因使用稳定小写码（如 output_validation_failed / llm_timeout），便于统计
            code = (outcome.degrade_reason or "degraded").split(":", 1)[0]
            error_kind = code[:32]
            latency_ms = outcome.call_log.latency_ms

    # 隐私信息是硬性安全底线：即使模型放行，也至少进入待审核
    if verdict.decision == "allow" and rule.reason_code == "RULE_PII":
        verdict = rule
        if source == "llm":
            source = "hybrid"

    record = ModerationRecord(
        content_type=content_type,
        content_id=content_id,
        user_id=user.id,
        decision=verdict.decision,
        reason_code=verdict.reason_code[:32] or "OK",
        reason_text=verdict.reason_text[:200],
        source=source,
        model=model,
        latency_ms=latency_ms,
        error_kind=error_kind,
        content_hash=content_hash(content),
        excerpt=_mask_excerpt(content),
    )
    db.add(record)
    # 先落审核记录：block 时业务层抛错回滚，也不会丢失本次审核留痕
    await db.commit()

    return ModerationOutcome(
        content_id=content_id,
        content_type=content_type,
        decision=verdict.decision,
        reason_code=verdict.reason_code,
        reason_text=verdict.reason_text,
        source=source,
        model=model,
        latency_ms=latency_ms,
        error_kind=error_kind,
    )


def moderation_payload(outcome: ModerationOutcome) -> dict:
    return {
        "decision": outcome.decision,
        "reason_code": outcome.reason_code,
        "reason": outcome.reason_text,
        "source": outcome.source,
        "model": outcome.model,
        "latency_ms": outcome.latency_ms,
        "error_kind": outcome.error_kind,
        "audit_content_id": outcome.content_id,
    }


def review_payload(action: ModerationAction | None) -> dict | None:
    """作者端与队列共用的处置结果摘要；未处置返回 None。"""
    if action is None:
        return None
    return {
        "action": action.action,
        "reason": action.reason,
        "reviewed_at": iso_now(action.created_at),
    }


async def latest_reviews(
    db: AsyncSession, *, content_type: str, content_ids: list[str]
) -> dict[str, ModerationAction]:
    """批量取每条内容最近一次处置，供作者端回显与队列展示。"""
    if not content_ids:
        return {}
    rows = (
        await db.scalars(
            select(ModerationAction)
            .where(
                ModerationAction.content_type == content_type,
                ModerationAction.content_id.in_(content_ids),
            )
            .order_by(ModerationAction.created_at.desc(), ModerationAction.id)
        )
    ).all()
    result: dict[str, ModerationAction] = {}
    for row in rows:
        result.setdefault(row.content_id, row)
    return result


__all__ = [
    "ModerationOutcome",
    "ModerationVerdict",
    "content_hash",
    "latest_reviews",
    "moderate_text",
    "moderation_payload",
    "review_payload",
    "rule_moderate",
]
