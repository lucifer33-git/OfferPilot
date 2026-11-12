"""应用配置：全部来自环境变量或 .env，禁止在代码中硬编码密钥。"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_PREFIX = "dev-only-insecure"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Agent-Job-Search API"
    app_version: str = "0.1.0"
    # 默认按生产环境校验：忘记设置 APP_ENV 时按最严格策略启动（fail-closed）
    app_env: Literal["local", "test", "staging", "production"] = "production"
    api_v1_prefix: str = "/api/v1"

    # 反向代理：只有 peer 地址命中该列表（逗号分隔）时才信任 X-Forwarded-For
    trusted_proxy_ips: str = ""

    # 跨域：逗号分隔的来源白名单；留空则不注册 CORS 中间件
    cors_allow_origins: str = ""
    cors_allow_credentials: bool = True

    # 持久化：本地默认 SQLite；生产（CloudBase）必须改为云数据库 MySQL
    database_url: str = "sqlite+aiosqlite:///./app.db"
    db_echo: bool = False
    # SQLite 并发写保护：WAL 模式 + busy_timeout，避免网关/探针请求下出现 database is locked
    sqlite_busy_timeout_ms: int = 5000
    # 上线闸门：生产环境禁止 SQLite（CloudBase 无持久盘），除非显式允许
    allow_sqlite_in_production: bool = False

    # 令牌：JWT_SECRET 必须由环境变量 / .env 注入，代码中不提供默认值
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "job-assistant"
    access_token_ttl_seconds: int = 1800
    refresh_token_ttl_seconds: int = 604800
    refresh_grace_seconds: int = 5

    # 验证码
    verification_code_ttl_seconds: int = 300
    verification_code_cooldown_seconds: int = 60
    verification_code_daily_limit: int = 5
    # 默认关闭验证码回显：本地调试需要显式设置 SMS_DEBUG_MODE=true
    sms_debug_mode: bool = False

    # 认证防刷
    login_max_failures: int = 10
    login_lock_seconds: int = 900
    login_ip_limit_per_minute: int = 5
    register_ip_limit_per_hour: int = 3
    verification_ip_limit_per_hour: int = 10
    # 进程内限流器的内存上限与过期键清理间隔（多 worker 时限额会按进程数放大）
    rate_limit_max_keys: int = 20000
    rate_limit_sweep_interval_seconds: int = 60

    # 公测注册总开关：关闭后短信/学号通道一律拒绝，返回 30010
    registration_open: bool = True
    # 公测名额上限（累计注册账号数）；0 表示不限制，满额返回 30011
    # 默认 2000 = 上财 1000 + 北邮 500 + 武汉理工 500；分学校名额见 school_seat_limits
    beta_seat_limit: int = 2000
    # 学校维度：代码、名称、学号规则、分学校名额、邀请码前缀，全部走配置
    school_codes: str = "SUFE,BUPT,WHUT"
    # 未带学校前缀的邀请码（历史写法）归属学校
    default_school_code: str = "SUFE"
    school_names: str = (
        '{"SUFE": "上海财经大学", "BUPT": "北京邮电大学", "WHUT": "武汉理工大学"}'
    )
    # 学号规则按学校配置：SUFE/BUPT 为 4 位年份 + 6 位编号；WHUT 为 10 + 两位年份 + 6 位编号
    school_student_id_patterns: str = (
        '{"SUFE": "^20(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$", '
        '"BUPT": "^20(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$", '
        '"WHUT": "^10(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$"}'
    )
    school_seat_limits: str = '{"SUFE": 1000, "BUPT": 500, "WHUT": 500}'
    # 邀请码前缀：以该前缀开头的邀请码归属对应学校（大小写不敏感）
    school_invite_prefixes: str = '{"SUFE": "sufe", "BUPT": "bupt", "WHUT": "whut"}'
    # 名额状态查询（公开只读）：按 IP 每分钟上限，只防高频刷，不与注册/登录限流共用
    registration_status_ip_limit_per_minute: int = 60
    # 团队招募申请：同 IP 每小时上限 + 同联系方式去重窗口
    team_application_ip_limit_per_hour: int = 3
    team_application_duplicate_window_hours: int = 24
    # 资料需求反馈：同一登录用户每小时上限（同岗位 24h 去重在业务层）
    learning_request_user_limit_per_hour: int = 5
    # 用户反馈：登录用户按 IP + 用户双窗口；游客（未登录）按更严格的 IP 窗口
    feedback_ip_limit_per_hour: int = 20
    feedback_user_limit_per_hour: int = 10
    feedback_guest_ip_limit_per_hour: int = 3
    # 同一联系方式在窗口内重复提交视为重复（返回 11002）
    feedback_duplicate_window_hours: int = 24
    feedback_content_max_length: int = 2000
    # 公测邀请码：逗号分隔，大小写不敏感；为空时 fail-closed（任何注册都 30012）
    beta_invite_codes: str = ""
    # 需要临时停用的邀请码（逗号分隔）；停用后仍保留在配置中，便于随时恢复
    beta_invite_codes_disabled: str = ""
    # 公测注册通道：student_id（学号直注） | sms（手机验证码） | both
    # 默认只开放短信通道（fail-closed）；学号通道必须显式配置才会开启
    registration_mode: Literal["sms", "student_id", "both"] = "sms"
    # 学号格式：4 位年份（2018–2035）+ 6 位编号，共 10 位 ASCII 数字
    # 例：2025111191；用 [0-9] 而不是 \d，避免把全角/其它 Unicode 数字判为合法
    student_id_pattern: str = r"^20(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$"
    # 可选白名单文件：每行一个学号；配置后仅白名单内学号可注册
    student_id_whitelist_file: str = ""
    # 生产环境显式开启学号直注；未开启时仅在非 production 生效
    student_id_public_beta: bool = False
    # 学号注册用户的额度（上财学生第一批用户享免费额度）
    student_id_entitlement_type: str = "SUFE_FREE"
    student_id_default_quota_remaining: int = 20
    # 学号直注限流：按 IP 与学号哈希分别限制（防枚举）
    student_id_ip_limit_per_hour: int = 5
    student_id_attempt_limit_per_hour: int = 3

    # 额度（MVP：简单计数，不做积分流水 / 充值 / 套餐）
    default_entitlement_type: str = "STANDARD"
    default_quota_remaining: int = 10
    # 演示账号不限额度；以手机号兜底，避免依赖种子数据里的类型字段
    demo_unlimited_phones: str = "13800000000"

    # 简历产物：本地开发落 backend/storage；CloudBase 必须切 COS（见文档）
    artifact_storage_dir: str = "storage"
    latex_engine: str = "xelatex"
    # 中文正文字体：Windows 用字体文件名 + 目录；Linux 需安装 Noto CJK 并改这两个配置
    latex_cjk_font_path: str = "C:/Windows/Fonts/"
    latex_cjk_font_name: str = "simsun.ttc"
    latex_compile_timeout_seconds: int = 60
    # 新用户注册后 N 天内简历生成免费、不扣额度；0 表示关闭免费窗口
    # 口径：now < users.created_at + N 天（按注册时刻起算，含第 N 天）
    resume_free_window_days: int = Field(default=14, ge=0)
    # 全局同时编译的简历任务数上限：2C4G 单 worker 建议 1–2，xelatex 是 CPU/内存瓶颈
    resume_compile_max_concurrency: int = Field(default=2, ge=1)
    # 全局排队上限（QUEUED 任务数，最小 1）：超过后创建请求直接返回 50006，避免静默卡死
    resume_queue_max_pending: int = Field(default=10, ge=1)
    # 单个任务在队列中的最长等待秒数：超时标记为可重试失败（RESUME_QUEUE_TIMEOUT）
    resume_queue_max_wait_seconds: int = Field(default=120, ge=1)

    # 分页：默认 20，上限 100（契约 00-conventions §4）
    pagination_default_size: int = 20
    pagination_max_size: int = 100

    # 看板推荐条数
    dashboard_recommend_limit: int = 6
    # 市场数据集来源说明（前端展示；切换采集链路时只改配置）
    job_dataset_source_note: str = "OfferPilot 岗位市场数据集（公开岗位信息聚合）"

    # 技术前沿动态（GitHub 公开仓库）：看板只读接口口径
    tech_frontier_source_note: str = (
        "GitHub 公开仓库数据（未认证 Search API 采集，仅含仓库级公开信息）"
    )
    tech_frontier_window_days: int = 30
    tech_frontier_default_page_size: int = 6
    tech_frontier_max_page_size: int = 50
    tech_frontier_top_n: int = 10

    # 学习规划（规则化生成；接入 AI 前先用配置承接未定口径）
    study_plan_max_tasks: int = 12
    study_plan_max_weeks: int = 12
    # 是否扣额度：MVP 暂不扣（TODO：产品确认后改为 True）
    study_plan_consume_quota: bool = False
    # 后台生成总超时：超时标记为可重试失败，避免前端无限轮询
    study_plan_generation_timeout_seconds: int = Field(default=300, ge=30)

    # 学习资源库：种子目录、抓取限制与缓存
    learning_import_dir: str = "data/learning"
    learning_fetch_timeout_seconds: float = 10.0
    learning_fetch_max_bytes: int = 2_000_000
    learning_fetch_cache_dir: str = "data/learning/.fetch_cache"
    # 首个管理员绑定：逗号分隔学号；默认空，不写死任何账号
    admin_bootstrap_student_ids: str = ""

    # 运行日志：落文件并轮转；request_id 统一注入日志格式
    log_file_enabled: bool = True
    log_dir: str = "logs"
    log_file_name: str = "app.log"
    log_level: str = "INFO"
    log_max_bytes: int = 10_000_000
    log_backup_count: int = 5

    # 私信（MVP 轮询，不做 WebSocket）
    messaging_max_body_length: int = 2000
    messaging_preview_length: int = 80

    # BYOK：用户自带模型配置。加密密钥缺失时功能标记为不可用（不阻断启动）
    ai_config_encryption_key: str = ""
    ai_probe_timeout_seconds: float = 10.0
    ai_config_write_limit_per_hour: int = 20
    # 仅 https；如需允许 http，把域名加入此逗号分隔白名单（仍会拦截私网/回环 IP）
    ai_http_allowed_hosts: str = ""
    # 显式放行本机/内网 LLM 网关（本机 Ollama、局域网地址）。逗号分隔主机名/IP，
    # 可含协议（如 `http://127.0.0.1:11434`）。留空则本机 Ollama 预设不可调用。
    # 一旦配置，仅该列表内的主机可走内网/回环；云元数据地址永远拒绝。
    ai_private_hosts: str = ""
    # 每用户每日 AI 调用 / token 上限（0 表示不限制）
    ai_daily_call_limit: int = 100
    ai_daily_token_limit: int = 100000

    # 平台级 AI 算力（超管配置的学校网关），用户未配置 BYOK 时回落使用
    # 自定义 base_url 主机白名单：逗号分隔；服务商预设域名默认放行
    platform_ai_allowed_hosts: str = ""
    # 全局每日预算：生产必须显式设置非 0 值；0 表示不限，仅用于本地联调
    # 默认值与个人日限额同量级，即使部署方漏配也不会出现「无限烧平台 key」
    platform_ai_daily_call_limit: int = 3000
    platform_ai_daily_token_limit: int = 10_000_000

    # 报告生成骨架（规则版）；接入 LangChain 后 model 字段由模型标识覆盖
    report_model_name: str = "rule-based-skeleton@v1"
    report_ttl_days: int = 30
    # 资料门槛为业务未定规则，先用配置项承接（TODO：产品冻结后改为固定口径）
    report_require_education: bool = True
    report_require_project: bool = True

    @model_validator(mode="after")
    def _validate_secret(self) -> Settings:
        if self.app_env in {"staging", "production"} and self.jwt_secret.startswith(
            DEV_SECRET_PREFIX
        ):
            raise ValueError("生产环境必须通过环境变量 JWT_SECRET 注入独立密钥")
        if not self.is_local and self.sms_debug_mode:
            raise ValueError("非本地环境必须关闭 SMS_DEBUG_MODE，避免验证码明文回显")
        if self.cors_allow_credentials and "*" in self.cors_origin_list:
            raise ValueError("CORS_ALLOW_ORIGINS 为 * 时不允许开启 credentials")
        return self

    @property
    def is_local(self) -> bool:
        return self.app_env in {"local", "test"}

    @property
    def file_logging_enabled(self) -> bool:
        """测试进程默认不落文件，避免在仓库里产生 logs/ 运行产物。"""
        return self.log_file_enabled and self.app_env != "test"

    @property
    def sms_registration_enabled(self) -> bool:
        return self.registration_mode in {"sms", "both"}

    @property
    def student_id_registration_enabled(self) -> bool:
        """学号直注开关：生产必须显式开启，否则只在非 production 生效。"""
        if self.registration_mode not in {"student_id", "both"}:
            return False
        return self.app_env != "production" or self.student_id_public_beta

    @property
    def platform_ai_allowed_host_set(self) -> frozenset[str]:
        """平台 AI 自定义 base_url 的域名白名单（小写、去空白）。"""
        return frozenset(
            item.strip().casefold()
            for item in self.platform_ai_allowed_hosts.split(",")
            if item.strip()
        )

    @property
    def ai_private_host_set(self) -> frozenset[str]:
        """显式放行的本机/内网 LLM 网关：去协议与端口，只留主机名/IP。"""
        return frozenset(
            item
            for raw in self.ai_private_hosts.split(",")
            if raw.strip()
            for item in [self._strip_host(raw)]
            if item
        )

    @staticmethod
    def _strip_host(raw: str) -> str:
        candidate = raw.strip().casefold()
        if "://" in candidate:
            candidate = candidate.split("://", 1)[1]
        candidate = candidate.split("/", 1)[0]
        # 仅当冒号后是端口（如 :11434）时剥离；IPv6 字面量保留
        if candidate.count(":") == 1:
            candidate = candidate.rsplit(":", 1)[0]
        return candidate

    @property
    def enabled_beta_invite_codes(self) -> frozenset[str]:
        """当前生效的邀请码集合（已剔除停用项）。"""

        def _split(raw: str) -> set[str]:
            return {token.strip().casefold() for token in raw.split(",") if token.strip()}

        disabled = _split(self.beta_invite_codes_disabled)
        return frozenset(_split(self.beta_invite_codes) - disabled)

    @staticmethod
    def _json_object(raw: str) -> dict[str, Any]:
        try:
            data = json.loads(raw or "{}")
        except (json.JSONDecodeError, TypeError):
            return {}
        return data if isinstance(data, dict) else {}

    @property
    def admin_bootstrap_entries(self) -> dict[str, tuple[str, str | None]]:
        """解析管理员引导配置：`学号[:角色[:学校]]`，逗号分隔。

        兼容历史写法：只写学号时按 `SUPER_ADMIN` + 空学校处理（与旧 ADMIN 语义一致）；
        例：`2025111191:SUPER_ADMIN:SUFE,2026123456:SCHOOL_ADMIN:BUPT`。
        """
        entries: dict[str, tuple[str, str | None]] = {}
        for raw in self.admin_bootstrap_student_ids.split(","):
            item = raw.strip()
            if not item:
                continue
            parts = [part.strip() for part in item.split(":")]
            student_id = parts[0]
            if not student_id:
                continue
            role = (parts[1].upper() if len(parts) > 1 and parts[1] else "SUPER_ADMIN")
            school = parts[2].upper() if len(parts) > 2 and parts[2] else None
            entries[student_id] = (role, school)
        return entries

    @property
    def admin_bootstrap_student_id_set(self) -> frozenset[str]:
        """启动/注册时需要绑定角色的学号集合；默认空表示不绑定任何账号。"""
        return frozenset(self.admin_bootstrap_entries)

    @property
    def school_code_list(self) -> list[str]:
        return [item.strip().upper() for item in self.school_codes.split(",") if item.strip()]

    @property
    def school_code_set(self) -> frozenset[str]:
        return frozenset(self.school_code_list)

    @property
    def school_name_map(self) -> dict[str, str]:
        return {
            str(key).upper(): str(value)
            for key, value in self._json_object(self.school_names).items()
        }

    @property
    def school_student_id_pattern_map(self) -> dict[str, str]:
        return {
            str(key).upper(): str(value)
            for key, value in self._json_object(self.school_student_id_patterns).items()
        }

    @property
    def school_seat_limit_map(self) -> dict[str, int]:
        mapping: dict[str, int] = {}
        for key, value in self._json_object(self.school_seat_limits).items():
            try:
                mapping[str(key).upper()] = int(value)
            except (TypeError, ValueError):
                continue
        return mapping

    @property
    def school_invite_prefix_map(self) -> dict[str, str]:
        configured = {
            str(key).upper(): str(value).casefold()
            for key, value in self._json_object(self.school_invite_prefixes).items()
        }
        return {
            code: configured.get(code, code.casefold()) for code in self.school_code_list
        }

    @property
    def default_school(self) -> str:
        candidate = self.default_school_code.strip().upper()
        if candidate in self.school_code_set:
            return candidate
        codes = self.school_code_list
        return codes[0] if codes else "SUFE"

    @property
    def trusted_proxy_set(self) -> frozenset[str]:
        """可信代理地址集合；为空表示直连部署，不采信任何转发头。"""
        return frozenset(
            item.strip() for item in self.trusted_proxy_ips.split(",") if item.strip()
        )

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS 白名单；留空时返回空列表，表示不注册跨域中间件。"""
        return [item.strip() for item in self.cors_allow_origins.split(",") if item.strip()]

    def validate_runtime(self) -> None:
        """启动期配置自检：关键项缺失/不合规直接拒绝启动（fail-closed）。"""
        if (
            self.app_env == "production"
            and self.database_url.startswith("sqlite")
            and not self.allow_sqlite_in_production
        ):
            raise RuntimeError(
                "生产环境禁止使用 SQLite（CloudBase 无持久盘）。"
                "请配置 DATABASE_URL=mysql+aiomysql://...；本地调试请设 APP_ENV=local。"
            )
        if self.app_env in {"staging", "production"} and not self.cors_origin_list:
            raise RuntimeError("生产/预发必须配置 CORS_ALLOW_ORIGINS，禁止空白名单上线")
        # 学号格式与白名单：配置即校验，避免带错误配置上线后静默放行/拒绝
        try:
            re.compile(self.student_id_pattern)
        except re.error as exc:
            raise RuntimeError("STUDENT_ID_PATTERN 不是合法的正则表达式") from exc
        # 学校维度配置自检：三校必须各有学号规则与名额，避免上线后某校无法注册
        if not self.school_code_list:
            raise RuntimeError("SCHOOL_CODES 不能为空")
        if self.default_school not in self.school_code_set:
            raise RuntimeError("DEFAULT_SCHOOL_CODE 必须命中 SCHOOL_CODES")
        patterns = self.school_student_id_pattern_map
        limits = self.school_seat_limit_map
        for code in self.school_code_list:
            pattern = patterns.get(code)
            if not pattern:
                raise RuntimeError(f"SCHOOL_STUDENT_ID_PATTERNS 缺少 {code} 的规则")
            try:
                re.compile(pattern)
            except re.error as exc:
                raise RuntimeError(f"{code} 的学号正则不合法") from exc
            if code not in limits:
                raise RuntimeError(f"SCHOOL_SEAT_LIMITS 缺少 {code} 的名额")
            if limits[code] < 0:
                raise RuntimeError(f"{code} 的分校名额不能为负数")
        valid_roles = {"USER", "SCHOOL_ADMIN", "SUPER_ADMIN"}
        for student_id, (role, school) in self.admin_bootstrap_entries.items():
            if role not in valid_roles:
                raise RuntimeError(
                    f"ADMIN_BOOTSTRAP_STUDENT_IDS 中 {student_id} 的角色非法：{role}"
                )
            if school and school not in self.school_code_set:
                raise RuntimeError(
                    f"ADMIN_BOOTSTRAP_STUDENT_IDS 中 {student_id} 的学校非法：{school}"
                )
        if self.student_id_whitelist_file:
            whitelist = Path(self.student_id_whitelist_file)
            if not whitelist.is_file():
                raise RuntimeError(
                    f"STUDENT_ID_WHITELIST_FILE 指向的文件不存在：{whitelist}"
                )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
