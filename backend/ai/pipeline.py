"""两条生成链路：L1 预生成 → L2 用户自带模型 → L3 模板降级。

分层顺序固定：
1. 先查预生成结果（零成本、零延迟，比赛/离线演示默认命中）；
2. 有用户模型配置时才调用在线模型（同一用户配置实例化，不共享全局模型）；
3. 任何异常（无配置、超时、限流、校验失败、配额超限）都落到模板，接口不返回 500。
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.exceptions import OutputParserException
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import ValidationError

from .cache import TTLCache
from .config import AISettings
from .facts import (
    build_learning_facts,
    build_report_facts,
)
from .fallback import template_learning_plan, template_report
from .guard import contains_injection, neutralize_untrusted
from .observability import METRICS, CallLog, CallLogger, Metrics, input_hash
from .postprocess import normalize_learning, normalize_report
from .precomputed import PrecomputedStore
from .prompts import (
    LEARNING_PARSER,
    LEARNING_PROMPT,
    LEARNING_PROMPT_VERSION,
    MODERATION_PARSER,
    MODERATION_PROMPT,
    MODERATION_PROMPT_VERSION,
    REPORT_PARSER,
    REPORT_PROMPT,
    REPORT_PROMPT_VERSION,
)
from .providers import ProviderError, build_chat_model
from .quota import UsageTracker, estimate_tokens
from .retrieval import NullRetriever, RetrievedDoc, Retriever
from .schemas import (
    LearningPlanDraft,
    ModerationVerdict,
    ProfileFacts,
    ReportDraft,
    ResourceFacts,
    SkillGap,
)
from .sources.job_market import JobMarketSource, JobMarketStats

# 这些异常来自我们自己的代码或依赖版本不匹配，不应被记成“上游响应异常”
_INTERNAL_ERROR_TYPES = (
    AttributeError,
    TypeError,
    NameError,
    ImportError,
    KeyError,
    IndexError,
    AssertionError,
)
_SECRET_PATTERN = re.compile(
    r"(sk-[A-Za-z0-9_-]{4,}|api[_-]?key\s*[=:]\s*\S+)", re.IGNORECASE
)


def _classify_unexpected_error(exc: Exception) -> str:
    """区分上游响应问题与本地代码异常，便于日志定位。"""
    if isinstance(exc, _INTERNAL_ERROR_TYPES):
        return "internal_error"
    return "bad_response"


def _safe_error_detail(exc: Exception) -> str:
    """异常类名 + 消息，去掉可能的密钥并截断；不记录请求体。"""
    detail = f"{type(exc).__name__}: {exc}".strip()
    detail = _SECRET_PATTERN.sub("[redacted]", detail)
    return detail[:300]


logger = logging.getLogger("ai.pipeline")

# 学习规划输出被截断时的重试提示：只要 4 个知识点，确保一次写得完
_TRUNCATION_RETRY_HINT = (
    "上一次输出因为长度限制被截断，JSON 不完整。请重新输出完整、合法的 JSON："
    "knowledge_points 最多 4 个；每个知识点 summary 控制在 150-220 字，"
    "key_points 3-4 条、每条不超过 80 字；exercises 保持 2 道。"
    "只输出 JSON，不要输出任何额外文字。"
)


class _TruncatedOutputError(Exception):
    """模型输出被 max_tokens 截断，且重试后仍不完整。"""


def _finish_reason(reply: object) -> str:
    metadata = getattr(reply, "response_metadata", None) or {}
    value = metadata.get("finish_reason") if isinstance(metadata, dict) else None
    return str(value or "")


def _model_attempts(model: object) -> int:
    """真实调用次数：至少 1 次，避免日志里出现 attempts=0 的假数据。"""
    return max(1, int(getattr(model, "last_attempts", 0) or 0))


def _looks_truncated(text: str) -> bool:
    """`finish_reason` 缺失时的兜底：对象 JSON 没有闭合即可判定为截断。"""
    body = text.strip()
    if body.startswith("```"):
        body = re.sub(r"^```[a-zA-Z]*\s*", "", body)
        body = re.sub(r"\s*```$", "", body).strip()
    if not body.startswith("{"):
        return False
    return not body.endswith("}")


def _learning_parse_detail(text: str) -> str:
    """把解析/校验失败定位到具体字段，不打印正文。"""
    body = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", body, re.S)
    if fence:
        body = fence.group(1).strip()
    start, end = body.find("{"), body.rfind("}")
    if start >= 0 and end > start:
        body = body[start : end + 1]
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        return f"invalid_json:{exc.msg}@{exc.pos}"
    try:
        LearningPlanDraft.model_validate(payload)
    except ValidationError as exc:
        fields = []
        for error in exc.errors()[:3]:
            loc = ".".join(str(part) for part in error["loc"]) or "root"
            fields.append(f"{loc}:{error['type']}")
        return "schema:" + ",".join(fields)
    return "schema:unknown"


@dataclass
class GenerationOutcome:
    content: ReportDraft | LearningPlanDraft | ModerationVerdict
    model_id: str
    source_tier: str
    degraded: bool
    degrade_reason: str | None
    call_log: CallLog
    cached: bool = False

    def to_public_dict(self) -> dict:
        """对接现有接口时可直接使用的字段（不含密钥与提示词）。"""

        return {
            "content": self.content.model_dump(),
            "model": self.model_id,
            "source_tier": self.source_tier,
            "is_degraded": self.degraded,
            "degrade_reason": self.degrade_reason,
        }


@dataclass
class ChatOutcome:
    """自由问答的单轮结果：无预生成、无模板降级，失败即抛 ProviderError。"""

    text: str
    model_id: str
    latency_ms: int
    prompt_chars: int
    output_chars: int
    call_log: CallLog


def _prompt_token_estimate(prompt_text: str) -> int:
    return estimate_tokens(prompt_text)


def _message_text(message: object) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return str(content)


def _content_chars(content: ReportDraft | LearningPlanDraft | ModerationVerdict) -> int:
    return len(json.dumps(content.model_dump(), ensure_ascii=False))


def _template_moderation() -> ModerationVerdict:
    """模型不可用时的占位结论；app 层会依据 source_tier 改用规则审核。"""
    return ModerationVerdict(
        decision="allow",
        reason_code="FALLBACK",
        reason="模型不可用，交由规则审核",
        categories=[],
    )


class AIPipeline:
    def __init__(
        self,
        *,
        source: JobMarketSource,
        settings: AISettings | None = None,
        model: BaseChatModel | None = None,
        model_config: object | None = None,
        retriever: Retriever | None = None,
        precomputed: PrecomputedStore | None = None,
        cache: TTLCache | None = None,
        metrics: Metrics | None = None,
        call_logger: CallLogger | None = None,
        usage: UsageTracker | None = None,
    ) -> None:
        self.source = source
        self.settings = settings or AISettings.from_env()
        self._model = model
        self._model_config = model_config
        self._retriever = retriever or NullRetriever()
        if precomputed is not None:
            self._precomputed = precomputed
        elif self.settings.precomputed_enabled:
            self._precomputed = PrecomputedStore(self.settings.precomputed_dir)
        else:
            self._precomputed = PrecomputedStore(None)
        self._cache = cache if cache is not None else TTLCache(self.settings.cache_ttl_seconds)
        self._metrics = metrics or METRICS
        self._logger = call_logger or CallLogger()
        self._usage = usage or UsageTracker()
        self._semaphore = threading.BoundedSemaphore(max(1, self.settings.max_concurrency))
        self._model_error: str | None = None
        self._model_built = False

    # ------------------------------------------------------------------
    # 模型解析与调用
    # ------------------------------------------------------------------
    def _resolve_model(self) -> BaseChatModel | None:
        if self._model is not None:
            return self._model
        if self._model_built:
            return None if self._model_error else self._model
        self._model_built = True
        if self._model_config is None:
            self._model_error = "no_user_model_config"
            return None
        try:
            self._model = build_chat_model(self._model_config, self.settings)  # type: ignore[arg-type]
        except (ValueError, TypeError):
            self._model_error = "invalid_model_config"
            return None
        return self._model

    @staticmethod
    def _model_id(model: BaseChatModel) -> str:
        provider = getattr(model, "provider_name", None) or getattr(model, "_llm_type", "model")
        name = getattr(model, "model_name", type(model).__name__)
        return f"{provider}:{name}"

    def _model_cache_key(self, model: BaseChatModel) -> str:
        base_url = getattr(model, "base_url", "") or ""
        base_hash = input_hash(base_url)[:8] if base_url else ""
        return f"{self._model_id(model)}#{base_hash}"

    def _invoke_with_limit(self, chain: object, variables: dict) -> object:
        with self._semaphore:
            return chain.invoke(variables)  # type: ignore[attr-defined]

    def _learn_model(
        self, model: BaseChatModel, *, budget: int | None = None
    ) -> BaseChatModel:
        """学习规划单独放大输出预算与请求超时，其它链路继续用全局设置。"""
        updates = {
            "max_output_tokens": int(budget or self.settings.learning_max_output_tokens),
            "request_timeout": float(self.settings.learning_timeout_seconds),
        }
        available = {key: value for key, value in updates.items() if hasattr(model, key)}
        if not available:
            return model
        try:
            return model.model_copy(update=available)
        except (TypeError, ValueError):
            return model

    # ------------------------------------------------------------------
    # 数据采集
    # ------------------------------------------------------------------
    async def _fetch_market(
        self, target_title: str, city: str | None
    ) -> tuple[JobMarketStats, list, bool]:
        try:
            stats = await self.source.stats(job_title=target_title, city=city)
            requirements = await self.source.requirements(
                job_title=target_title, city=city, limit=3
            )
            return stats, list(requirements), False
        except Exception:  # noqa: BLE001 数据源失败必须降级而不是中断
            return (
                JobMarketStats(
                    job_title=target_title,
                    city=city,
                    sample_size=0,
                    source_coverage=0.0,
                ),
                [],
                True,
            )

    async def _fetch_docs(self, query: str) -> list[RetrievedDoc]:
        try:
            return await self._retriever.search(query, limit=3)
        except Exception:  # noqa: BLE001 RAG 失败视为零命中
            return []

    # ------------------------------------------------------------------
    # 日志与指标
    # ------------------------------------------------------------------
    def _record(
        self,
        *,
        log: CallLog,
        start: float,
    ) -> None:
        log.latency_ms = int((time.perf_counter() - start) * 1000)
        self._logger.record(log)
        self._metrics.record(
            status=log.status,
            latency_ms=log.latency_ms,
            cache_hit=log.cache_hit,
        )

    # ------------------------------------------------------------------
    # 自由问答（站内助手）
    # ------------------------------------------------------------------
    def chat(
        self,
        *,
        history: Sequence[dict[str, str]],
        system_prompt: str,
        prompt_version: str,
        request_id: str | None = None,
    ) -> ChatOutcome:
        """单轮自由问答：失败直接抛 ProviderError，不降级成模板回答。"""
        model = self._resolve_model()
        if model is None:
            raise ProviderError(self._model_error or "no_user_model_config")

        messages = [SystemMessage(content=system_prompt)]
        for item in history:
            role = item.get("role")
            content = item.get("content") or ""
            if role == "assistant":
                messages.append(AIMessage(content=content))
            else:
                messages.append(HumanMessage(content=content))

        prompt_chars = sum(len(getattr(item, "content", "") or "") for item in messages)
        hash_value = input_hash([system_prompt, *history])
        start = time.perf_counter()
        try:
            with self._semaphore:
                result = model.invoke(messages)
        except ProviderError as exc:
            self._record(
                log=CallLog(
                    chain="assistant",
                    prompt_version=prompt_version,
                    provider="",
                    model=self._model_id(model),
                    source_tier="llm",
                    input_hash=hash_value,
                    prompt_chars=prompt_chars,
                    output_chars=0,
                    latency_ms=0,
                    attempts=_model_attempts(model),
                    status="failed",
                    error_kind=exc.kind,
                    request_id=request_id,
                ),
                start=start,
            )
            raise
        except Exception as exc:  # noqa: BLE001 上游异常统一转可读错误
            error_kind = _classify_unexpected_error(exc)
            self._record(
                log=CallLog(
                    chain="assistant",
                    prompt_version=prompt_version,
                    provider="",
                    model=self._model_id(model),
                    source_tier="llm",
                    input_hash=hash_value,
                    prompt_chars=prompt_chars,
                    output_chars=0,
                    latency_ms=0,
                    attempts=_model_attempts(model),
                    status="failed",
                    error_kind=error_kind,
                    degrade_reason=_safe_error_detail(exc),
                    request_id=request_id,
                ),
                start=start,
            )
            raise ProviderError(error_kind) from exc

        text = _message_text(result).strip()
        if not text:
            self._record(
                log=CallLog(
                    chain="assistant",
                    prompt_version=prompt_version,
                    provider="",
                    model=self._model_id(model),
                    source_tier="llm",
                    input_hash=hash_value,
                    prompt_chars=prompt_chars,
                    output_chars=0,
                    latency_ms=0,
                    attempts=_model_attempts(model),
                    status="failed",
                    error_kind="empty_response",
                    request_id=request_id,
                ),
                start=start,
            )
            raise ProviderError("bad_response")

        model_id = self._model_id(model)
        provider = model_id.split(":", 1)[0]
        log = CallLog(
            chain="assistant",
            prompt_version=prompt_version,
            provider=provider,
            model=model_id,
            source_tier="llm",
            input_hash=hash_value,
            prompt_chars=prompt_chars,
            output_chars=len(text),
            latency_ms=0,
            attempts=_model_attempts(model),
            status="success",
            request_id=request_id,
        )
        self._record(log=log, start=start)
        return ChatOutcome(
            text=text,
            model_id=model_id,
            latency_ms=log.latency_ms,
            prompt_chars=prompt_chars,
            output_chars=len(text),
            call_log=log,
        )

    def _precomputed_outcome(
        self,
        *,
        content: ReportDraft | LearningPlanDraft,
        model_id: str,
        chain: str,
        prompt_version: str,
        request_id: str | None,
        start: float,
        hash_value: str,
    ) -> GenerationOutcome:
        log = CallLog(
            chain=chain,
            prompt_version=prompt_version,
            provider="precomputed",
            model=model_id,
            source_tier="precomputed",
            input_hash=hash_value,
            prompt_chars=0,
            output_chars=_content_chars(content),
            latency_ms=0,
            attempts=0,
            status="success",
            cache_hit=True,
            request_id=request_id,
        )
        self._record(log=log, start=start)
        return GenerationOutcome(
            content=content,
            model_id=model_id,
            source_tier="precomputed",
            degraded=False,
            degrade_reason=None,
            call_log=log,
            cached=True,
        )

    def _cache_outcome(
        self,
        *,
        content: ReportDraft | LearningPlanDraft,
        model_id: str,
        chain: str,
        prompt_version: str,
        request_id: str | None,
        start: float,
        hash_value: str,
    ) -> GenerationOutcome:
        log = CallLog(
            chain=chain,
            prompt_version=prompt_version,
            provider="cache",
            model=model_id,
            source_tier="llm",
            input_hash=hash_value,
            prompt_chars=0,
            output_chars=_content_chars(content),
            latency_ms=0,
            attempts=0,
            status="success",
            cache_hit=True,
            request_id=request_id,
        )
        self._record(log=log, start=start)
        return GenerationOutcome(
            content=content,
            model_id=model_id,
            source_tier="llm",
            degraded=False,
            degrade_reason=None,
            call_log=log,
            cached=True,
        )

    def _degrade(
        self,
        *,
        content: ReportDraft | LearningPlanDraft,
        chain: str,
        prompt_version: str,
        reason: str,
        request_id: str | None,
        prompt_chars: int,
        flags: tuple[str, ...],
        start: float,
        hash_value: str,
        error_kind: str | None = None,
        attempts: int = 0,
        output_chars: int | None = None,
    ) -> GenerationOutcome:
        log = CallLog(
            chain=chain,
            prompt_version=prompt_version,
            provider="template",
            model="template:v0.1",
            source_tier="template",
            input_hash=hash_value,
            prompt_chars=prompt_chars,
            output_chars=(
                output_chars if output_chars is not None else _content_chars(content)
            ),
            latency_ms=0,
            attempts=attempts,
            status="degraded",
            degrade_reason=reason,
            error_kind=error_kind,
            injection_flags=flags,
            request_id=request_id,
        )
        self._record(log=log, start=start)
        return GenerationOutcome(
            content=content,
            model_id="template:v0.1",
            source_tier="template",
            degraded=True,
            degrade_reason=reason,
            call_log=log,
        )

    # ------------------------------------------------------------------
    # 求职报告
    # ------------------------------------------------------------------
    async def generate_report(
        self,
        *,
        profile: ProfileFacts,
        target_title: str,
        city: str | None = None,
        focus: Sequence[str] = (),
        case_id: str | None = None,
        user_id: str | None = None,
        request_id: str | None = None,
    ) -> GenerationOutcome:
        start = time.perf_counter()
        stats, requirements, _source_failed = await self._fetch_market(target_title, city)
        docs = await self._fetch_docs(target_title)
        facts = build_report_facts(
            profile=profile,
            target_title=target_title,
            city=city,
            focus=focus,
            stats=stats,
            requirements=requirements,
            docs=docs,
        )
        payload, flags = facts.to_prompt()
        facts_hash = input_hash(
            {
                "chain": "report",
                "prompt": REPORT_PROMPT_VERSION,
                "facts": payload,
            }
        )

        hit = self._precomputed.get_report(case_id, facts_hash)
        if hit is not None and hit.report is not None:
            return self._precomputed_outcome(
                content=hit.report,
                model_id=hit.entry.model,
                chain="report",
                prompt_version=REPORT_PROMPT_VERSION,
                request_id=request_id,
                start=start,
                hash_value=facts_hash,
            )

        model = self._resolve_model()
        if model is None:
            return self._degrade(
                content=template_report(facts),
                chain="report",
                prompt_version=REPORT_PROMPT_VERSION,
                reason=self._model_error or "no_user_model_config",
                request_id=request_id,
                prompt_chars=0,
                flags=flags,
                start=start,
                hash_value=facts_hash,
            )

        model_id = self._model_id(model)
        cache_key = input_hash(
            {
                "chain": "report",
                "prompt": REPORT_PROMPT_VERSION,
                "facts": facts_hash,
                "model": self._model_cache_key(model),
            }
        )
        cached = self._cache.get(cache_key)
        if isinstance(cached, ReportDraft):
            return self._cache_outcome(
                content=cached,
                model_id=model_id,
                chain="report",
                prompt_version=REPORT_PROMPT_VERSION,
                request_id=request_id,
                start=start,
                hash_value=facts_hash,
            )

        variables = {
            "target_title": neutralize_untrusted(target_title, max_chars=80).text,
            "facts_json": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        }
        rendered = REPORT_PROMPT.format(**variables)
        if len(rendered) > self.settings.max_prompt_chars:
            return self._degrade(
                content=template_report(facts),
                chain="report",
                prompt_version=REPORT_PROMPT_VERSION,
                reason="prompt_too_long",
                request_id=request_id,
                prompt_chars=len(rendered),
                flags=flags,
                start=start,
                hash_value=facts_hash,
            )

        estimated = _prompt_token_estimate(rendered)
        decision = self._usage.reserve(user_id, estimated, self.settings)
        if not decision.allowed:
            return self._degrade(
                content=template_report(facts),
                chain="report",
                prompt_version=REPORT_PROMPT_VERSION,
                reason=f"usage_limit_exceeded:{decision.reason}",
                request_id=request_id,
                prompt_chars=len(rendered),
                flags=flags,
                start=start,
                hash_value=facts_hash,
            )

        try:
            reply = await asyncio.wait_for(
                asyncio.to_thread(self._invoke_with_limit, REPORT_PROMPT | model, variables),
                timeout=self.settings.request_timeout_seconds * (self.settings.max_retries + 1) + 2,
            )
            text = _message_text(reply)
            if contains_injection(text):
                raise ValueError("model_output_contains_injection")
            draft = REPORT_PARSER.parse(text)
            content = normalize_report(draft, facts)
            usage = getattr(reply, "usage_metadata", None) or {}
            actual = int(usage.get("total_tokens") or estimate_tokens(text) + estimated)
            self._usage.settle(user_id, estimated, actual)
            self._cache.set(cache_key, content)
            log = CallLog(
                chain="report",
                prompt_version=REPORT_PROMPT_VERSION,
                provider=getattr(model, "provider_name", "model"),
                model=model_id,
                source_tier="llm",
                input_hash=facts_hash,
                prompt_chars=len(rendered),
                output_chars=len(text),
                latency_ms=0,
                attempts=int(getattr(model, "last_attempts", 1)),
                status="success",
                injection_flags=flags,
                request_id=request_id,
            )
            self._record(log=log, start=start)
            return GenerationOutcome(
                content=content,
                model_id=model_id,
                source_tier="llm",
                degraded=False,
                degrade_reason=None,
                call_log=log,
            )
        except TimeoutError:
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = "llm_timeout", "TimeoutError"
        except ProviderError as exc:
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = f"llm_{exc.kind}", "ProviderError"
        except (OutputParserException, ValidationError, ValueError):
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = "output_validation_failed", "OutputValidationError"
        except Exception:  # noqa: BLE001 兜底降级，接口不 500
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = "llm_error", "UnknownModelError"

        return self._degrade(
            content=template_report(facts),
            chain="report",
            prompt_version=REPORT_PROMPT_VERSION,
            reason=reason,
            request_id=request_id,
            prompt_chars=len(rendered),
            flags=flags,
            start=start,
            hash_value=facts_hash,
            error_kind=error_kind,
            attempts=_model_attempts(model),
        )

    # ------------------------------------------------------------------
    # 学习规划
    # ------------------------------------------------------------------
    async def generate_learning_plan(
        self,
        *,
        profile: ProfileFacts,
        target_title: str,
        weeks: int = 8,
        resources: Sequence[ResourceFacts] = (),
        known_gaps: Sequence[SkillGap] | None = None,
        case_id: str | None = None,
        user_id: str | None = None,
        request_id: str | None = None,
    ) -> GenerationOutcome:
        start = time.perf_counter()
        stats: JobMarketStats | None = None
        requirements: list = []
        docs = await self._fetch_docs(target_title)
        if known_gaps is None:
            stats, requirements, _failed = await self._fetch_market(target_title, profile.city)

        facts = build_learning_facts(
            profile=profile,
            target_title=target_title,
            weeks=max(1, min(weeks, 24)),
            resources=resources,
            known_gaps=known_gaps,
            stats=stats,
            requirements=requirements,
            docs=docs,
        )
        payload, flags = facts.to_prompt()
        facts_hash = input_hash(
            {
                "chain": "learning",
                "prompt": LEARNING_PROMPT_VERSION,
                "facts": payload,
            }
        )

        hit = self._precomputed.get_learning(case_id, facts_hash)
        if hit is not None and hit.learning is not None:
            return self._precomputed_outcome(
                content=hit.learning,
                model_id=hit.entry.model,
                chain="learning",
                prompt_version=LEARNING_PROMPT_VERSION,
                request_id=request_id,
                start=start,
                hash_value=facts_hash,
            )

        model = self._resolve_model()
        if model is None:
            return self._degrade(
                content=template_learning_plan(facts),
                chain="learning",
                prompt_version=LEARNING_PROMPT_VERSION,
                reason=self._model_error or "no_user_model_config",
                request_id=request_id,
                prompt_chars=0,
                flags=flags,
                start=start,
                hash_value=facts_hash,
            )

        model_id = self._model_id(model)
        cache_key = input_hash(
            {
                "chain": "learning",
                "prompt": LEARNING_PROMPT_VERSION,
                "facts": facts_hash,
                "model": self._model_cache_key(model),
            }
        )
        cached = self._cache.get(cache_key)
        if isinstance(cached, LearningPlanDraft):
            return self._cache_outcome(
                content=cached,
                model_id=model_id,
                chain="learning",
                prompt_version=LEARNING_PROMPT_VERSION,
                request_id=request_id,
                start=start,
                hash_value=facts_hash,
            )

        variables = {
            "target_title": neutralize_untrusted(target_title, max_chars=80).text,
            "facts_json": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        }
        rendered = LEARNING_PROMPT.format(**variables)
        if len(rendered) > self.settings.max_prompt_chars:
            return self._degrade(
                content=template_learning_plan(facts),
                chain="learning",
                prompt_version=LEARNING_PROMPT_VERSION,
                reason="prompt_too_long",
                request_id=request_id,
                prompt_chars=len(rendered),
                flags=flags,
                start=start,
                hash_value=facts_hash,
            )

        estimated = _prompt_token_estimate(rendered)
        decision = self._usage.reserve(user_id, estimated, self.settings)
        if not decision.allowed:
            return self._degrade(
                content=template_learning_plan(facts),
                chain="learning",
                prompt_version=LEARNING_PROMPT_VERSION,
                reason=f"usage_limit_exceeded:{decision.reason}",
                request_id=request_id,
                prompt_chars=len(rendered),
                flags=flags,
                start=start,
                hash_value=facts_hash,
            )

        learning_model = self._learn_model(model)
        retry_model = self._learn_model(
            model, budget=min(8192, self.settings.learning_max_output_tokens + 1024)
        )
        timeout = (
            self.settings.learning_timeout_seconds * (self.settings.max_retries + 1) + 5
        )
        prompt_messages = LEARNING_PROMPT.format_messages(**variables)
        attempts = 0
        actual_tokens = 0
        output_chars = 0
        text = ""

        def _call(target: BaseChatModel, messages: object) -> object:
            with self._semaphore:
                return target.invoke(messages)  # type: ignore[arg-type]

        async def _invoke(target: BaseChatModel, messages: object) -> object:
            nonlocal attempts, actual_tokens
            attempts += 1
            reply_obj = await asyncio.wait_for(
                asyncio.to_thread(_call, target, messages), timeout=timeout
            )
            usage_metadata = getattr(reply_obj, "usage_metadata", None) or {}
            actual_tokens += int(usage_metadata.get("total_tokens") or 0)
            return reply_obj

        try:
            reply = await _invoke(learning_model, prompt_messages)
            text = _message_text(reply)
            output_chars = len(text)
            if _finish_reason(reply) == "length" or _looks_truncated(text):
                logger.warning(
                    "学习规划输出被截断，按缩减版提示重试一次 chain=learning "
                    "finish=%s chars=%s",
                    _finish_reason(reply) or "unknown",
                    output_chars,
                )
                reply = await _invoke(
                    retry_model,
                    [*prompt_messages, HumanMessage(content=_TRUNCATION_RETRY_HINT)],
                )
                text = _message_text(reply)
                output_chars = len(text)
                if _finish_reason(reply) == "length" or _looks_truncated(text):
                    raise _TruncatedOutputError(
                        f"finish={_finish_reason(reply) or 'unknown'},"
                        f"chars={output_chars},attempts={attempts}"
                    )
            if contains_injection(text):
                raise ValueError("model_output_contains_injection")
            draft = LEARNING_PARSER.parse(text)
            content = normalize_learning(draft, facts)
            self._usage.settle(
                user_id, estimated, actual_tokens or estimate_tokens(text) + estimated
            )
            self._cache.set(cache_key, content)
            log = CallLog(
                chain="learning",
                prompt_version=LEARNING_PROMPT_VERSION,
                provider=getattr(model, "provider_name", "model"),
                model=model_id,
                source_tier="llm",
                input_hash=facts_hash,
                prompt_chars=len(rendered),
                output_chars=len(text),
                latency_ms=0,
                attempts=attempts,
                status="success",
                injection_flags=flags,
                request_id=request_id,
            )
            self._record(log=log, start=start)
            return GenerationOutcome(
                content=content,
                model_id=model_id,
                source_tier="llm",
                degraded=False,
                degrade_reason=None,
                call_log=log,
            )
        except _TruncatedOutputError as exc:
            self._usage.settle(user_id, estimated, actual_tokens or estimated)
            reason, error_kind = f"output_truncated:{exc}", "OutputTruncated"
        except TimeoutError:
            self._usage.settle(user_id, estimated, actual_tokens or estimated)
            reason, error_kind = "llm_timeout", "TimeoutError"
        except ProviderError as exc:
            self._usage.settle(user_id, estimated, actual_tokens or estimated)
            reason, error_kind = f"llm_{exc.kind}", "ProviderError"
        except OutputParserException:
            self._usage.settle(user_id, estimated, actual_tokens or estimated)
            reason = f"output_validation_failed:{_learning_parse_detail(text)}"
            error_kind = "OutputValidationError"
        except (ValidationError, ValueError) as exc:
            self._usage.settle(user_id, estimated, actual_tokens or estimated)
            reason = f"output_validation_failed:{_safe_error_detail(exc)[:200]}"
            error_kind = "OutputValidationError"
        except Exception as exc:  # noqa: BLE001 兜底降级，接口不 500
            self._usage.settle(user_id, estimated, actual_tokens or estimated)
            reason = f"llm_error:{_safe_error_detail(exc)[:200]}"
            error_kind = "UnknownModelError"

        return self._degrade(
            content=template_learning_plan(facts),
            chain="learning",
            prompt_version=LEARNING_PROMPT_VERSION,
            reason=reason,
            request_id=request_id,
            prompt_chars=len(rendered),
            flags=flags,
            start=start,
            hash_value=facts_hash,
            error_kind=error_kind,
            attempts=attempts,
            output_chars=output_chars,
        )


    # ------------------------------------------------------------------
    # 社区内容审核
    # ------------------------------------------------------------------
    async def moderate(
        self,
        *,
        content: str,
        content_type: str,
        user_id: str | None = None,
        request_id: str | None = None,
    ) -> GenerationOutcome:
        """对帖子/评论做审核；模型不可用时返回 template 结论，由 app 层降级规则。"""
        start = time.perf_counter()
        cleaned = neutralize_untrusted(content, max_chars=2000)
        payload = {"content_type": content_type, "content": cleaned.text}
        content_hash = input_hash(
            {
                "chain": "moderation",
                "prompt": MODERATION_PROMPT_VERSION,
                "content": payload,
            }
        )

        model = self._resolve_model()
        if model is None:
            return self._degrade(
                content=_template_moderation(),
                chain="moderation",
                prompt_version=MODERATION_PROMPT_VERSION,
                reason=self._model_error or "no_user_model_config",
                request_id=request_id,
                prompt_chars=0,
                flags=cleaned.flags,
                start=start,
                hash_value=content_hash,
            )

        model_id = self._model_id(model)
        cache_key = input_hash(
            {
                "chain": "moderation",
                "prompt": MODERATION_PROMPT_VERSION,
                "content": content_hash,
                "model": self._model_cache_key(model),
            }
        )
        cached = self._cache.get(cache_key)
        if isinstance(cached, ModerationVerdict):
            return self._cache_outcome(
                content=cached,
                model_id=model_id,
                chain="moderation",
                prompt_version=MODERATION_PROMPT_VERSION,
                request_id=request_id,
                start=start,
                hash_value=content_hash,
            )

        variables = {
            "content_type": content_type,
            "content_json": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        }
        rendered = MODERATION_PROMPT.format(**variables)
        if len(rendered) > self.settings.max_prompt_chars:
            return self._degrade(
                content=_template_moderation(),
                chain="moderation",
                prompt_version=MODERATION_PROMPT_VERSION,
                reason="prompt_too_long",
                request_id=request_id,
                prompt_chars=len(rendered),
                flags=cleaned.flags,
                start=start,
                hash_value=content_hash,
            )

        estimated = _prompt_token_estimate(rendered)
        decision = self._usage.reserve(user_id, estimated, self.settings)
        if not decision.allowed:
            return self._degrade(
                content=_template_moderation(),
                chain="moderation",
                prompt_version=MODERATION_PROMPT_VERSION,
                reason=f"usage_limit_exceeded:{decision.reason}",
                request_id=request_id,
                prompt_chars=len(rendered),
                flags=cleaned.flags,
                start=start,
                hash_value=content_hash,
            )

        try:
            reply = await asyncio.wait_for(
                asyncio.to_thread(
                    self._invoke_with_limit, MODERATION_PROMPT | model, variables
                ),
                timeout=self.settings.request_timeout_seconds
                * (self.settings.max_retries + 1)
                + 2,
            )
            text = _message_text(reply)
            if contains_injection(text):
                raise ValueError("model_output_contains_injection")
            verdict = MODERATION_PARSER.parse(text)
            content_verdict = ModerationVerdict(
                decision=verdict.decision,
                reason_code=(verdict.reason_code or "OK")[:32].upper(),
                reason=verdict.reason[:200],
                categories=[item[:32] for item in verdict.categories[:6]],
            )
            usage = getattr(reply, "usage_metadata", None) or {}
            actual = int(usage.get("total_tokens") or estimate_tokens(text) + estimated)
            self._usage.settle(user_id, estimated, actual)
            self._cache.set(cache_key, content_verdict)
            log = CallLog(
                chain="moderation",
                prompt_version=MODERATION_PROMPT_VERSION,
                provider=getattr(model, "provider_name", "model"),
                model=model_id,
                source_tier="llm",
                input_hash=content_hash,
                prompt_chars=len(rendered),
                output_chars=len(text),
                latency_ms=0,
                attempts=int(getattr(model, "last_attempts", 1)),
                status="success",
                injection_flags=cleaned.flags,
                request_id=request_id,
            )
            self._record(log=log, start=start)
            return GenerationOutcome(
                content=content_verdict,
                model_id=model_id,
                source_tier="llm",
                degraded=False,
                degrade_reason=None,
                call_log=log,
            )
        except TimeoutError:
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = "llm_timeout", "TimeoutError"
        except ProviderError as exc:
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = f"llm_{exc.kind}", "ProviderError"
        except (OutputParserException, ValidationError, ValueError):
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = "output_validation_failed", "OutputValidationError"
        except Exception:  # noqa: BLE001 兜底降级，审核失败不阻断发帖
            self._usage.settle(user_id, estimated, estimated)
            reason, error_kind = "llm_error", "UnknownModelError"

        return self._degrade(
            content=_template_moderation(),
            chain="moderation",
            prompt_version=MODERATION_PROMPT_VERSION,
            reason=reason,
            request_id=request_id,
            prompt_chars=len(rendered),
            flags=cleaned.flags,
            start=start,
            hash_value=content_hash,
            error_kind=error_kind,
            attempts=_model_attempts(model),
        )


__all__ = ["AIPipeline", "GenerationOutcome"]
