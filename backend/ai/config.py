"""AI 层配置：只从环境变量读取，代码中不提供任何密钥默认值。

设计要点：
- 所有密钥都没有默认值；缺失时 `resolve_provider` 返回空，由上层走模板降级。
- 配置对象只保存非敏感参数，密钥在解析 provider 时临时读取，不进入日志与序列化。
- 配置项均可通过 `AI_*` 环境变量覆盖，便于比赛现场与本地演示切换。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# 预生成结果默认目录：随包分发，前端/比赛演示可直接读取
DEFAULT_PRECOMPUTED_DIR = Path(__file__).resolve().parent / "precomputed"

# 各供应商的 OpenAI 兼容端点与密钥环境变量名（仅记录变量名，不记录值）
@dataclass(frozen=True)
class ProviderPreset:
    name: str
    key_env: str | None
    base_url: str
    default_model: str
    # 是否允许“无密钥”自动探测（目前仅本地 Ollama）
    keyless: bool = False


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    # 优先项：DeepSeek
    "deepseek": ProviderPreset(
        name="deepseek",
        key_env="DEEPSEEK_API_KEY",
        base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
    ),
    # 次选：阿里百炼（通义）OpenAI 兼容模式
    "qwen": ProviderPreset(
        name="qwen",
        key_env="DASHSCOPE_API_KEY",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        default_model="qwen-plus",
    ),
    # 可选：本机 Ollama，仅演示/内网使用
    "ollama": ProviderPreset(
        name="ollama",
        key_env=None,
        base_url="http://127.0.0.1:11434/v1",
        default_model="qwen2.5:7b",
        keyless=True,
    ),
    # 通用 OpenAI 兼容入口，便于将来替换任意兼容服务
    "openai": ProviderPreset(
        name="openai",
        key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
    ),
}

# 自动探测顺序：DeepSeek → 百炼 → Ollama → OpenAI
AUTO_PROVIDER_ORDER = ("deepseek", "qwen", "ollama", "openai")

SUPPORTED_PROVIDERS = ("auto", "none", *PROVIDER_PRESETS)


def _env_str(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else default


def _env_int(name: str, default: int) -> int:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = _env_str(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AISettings:
    """非敏感运行参数；密钥不在此对象中保存。"""

    provider: str = "auto"
    model: str | None = None
    base_url: str | None = None
    temperature: float = 0.2
    # 单次请求的输出 token 上限
    max_output_tokens: int = 1200
    # 学习规划链路单独的输出预算：6 个知识点 ×（summary 150+ 字 + 要点 + 练习）
    # 实测 1200 会在 2716 字符处截断，4096 仍写不完 6 个点，这里默认 6144；
    # 只作用于 learning 链路，其它链路继续用 max_output_tokens。
    learning_max_output_tokens: int = 6144
    # 学习规划是长输出链路，单次 HTTP 请求超时需要比短链路宽松
    learning_timeout_seconds: float = 90.0
    # 单次请求的提示词字符上限（中文按约 2 字符 ≈ 1 token 估算）
    max_prompt_chars: int = 9000
    request_timeout_seconds: float = 20.0
    max_retries: int = 2
    max_concurrency: int = 2
    cache_ttl_seconds: int = 600
    # 每用户每日在线模型调用上限；0 表示不限制
    max_calls_per_user_day: int = 20
    # 每用户每日 token 上限；0 表示不限制
    max_tokens_per_user_day: int = 60000
    # L1：是否优先读取预生成结果
    precomputed_enabled: bool = True
    precomputed_dir: str = str(DEFAULT_PRECOMPUTED_DIR)

    @classmethod
    def from_env(cls) -> AISettings:
        provider = (_env_str("AI_PROVIDER", "auto") or "auto").lower()
        if provider not in SUPPORTED_PROVIDERS:
            provider = "auto"
        return cls(
            provider=provider,
            model=_env_str("AI_MODEL"),
            base_url=_env_str("AI_BASE_URL"),
            temperature=_env_float("AI_TEMPERATURE", 0.2),
            max_output_tokens=max(64, _env_int("AI_MAX_OUTPUT_TOKENS", 1200)),
            learning_max_output_tokens=max(
                1024, _env_int("AI_LEARNING_MAX_OUTPUT_TOKENS", 6144)
            ),
            learning_timeout_seconds=max(
                5.0, _env_float("AI_LEARNING_TIMEOUT_SECONDS", 90.0)
            ),
            max_prompt_chars=max(1000, _env_int("AI_MAX_PROMPT_CHARS", 9000)),
            request_timeout_seconds=max(1.0, _env_float("AI_TIMEOUT_SECONDS", 20.0)),
            max_retries=max(0, _env_int("AI_MAX_RETRIES", 2)),
            max_concurrency=max(1, _env_int("AI_MAX_CONCURRENCY", 2)),
            cache_ttl_seconds=max(0, _env_int("AI_CACHE_TTL_SECONDS", 600)),
            max_calls_per_user_day=max(0, _env_int("AI_MAX_CALLS_PER_USER_DAY", 20)),
            max_tokens_per_user_day=max(0, _env_int("AI_MAX_TOKENS_PER_USER_DAY", 60000)),
            precomputed_enabled=_env_bool("AI_PRECOMPUTED_ENABLED", True),
            precomputed_dir=_env_str("AI_PRECOMPUTED_DIR", str(DEFAULT_PRECOMPUTED_DIR))
            or str(DEFAULT_PRECOMPUTED_DIR),
        )
