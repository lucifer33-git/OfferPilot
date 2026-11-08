"""简历生成服务：读取画像 → 渲染 LaTeX → 编译 PDF → 落产物。

任务化流程（异步）：
- `POST /resumes` 只创建任务（QUEUED）并立即返回，编译在响应之后的
  BackgroundTasks 中执行（`run_task`），前端轮询 `GET /resumes/{task_id}`；
- 状态机：QUEUED → PROCESSING → SUCCEEDED / FAILED / TIMEOUT；
- 编译用子进程调用 xelatex/lualatex（`asyncio.to_thread` + `subprocess.run`），
  不阻塞事件循环；超时由 `LATEX_COMPILE_TIMEOUT_SECONDS` 控制，超时强杀并清理临时目录；
- 产物元数据入库，文件落 `artifact_storage_dir`；数据库只存相对 object_key，
  上线切 COS 时替换存储适配层即可，表结构不变。

局限（生产 TODO）：
- BackgroundTasks 在 Web 进程内执行，进程重启会丢失队列中的任务；
  正式环境应换成任务队列 / 独立编译服务（CloudBase 需带 TeX Live 的镜像）。

安全：
- 文件名与路径由服务端固定，不拼接用户输入，避免路径穿越；
- 编译使用参数列表调用（无 shell）；错误只返回结构化可读文案，
  不回传 stderr / 编译日志原文。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.db import session as db_session
from app.models import (
    Job,
    ResumeArtifact,
    ResumeTask,
    User,
)
from app.schemas.resume import ResumeCreate
from app.services import profile as profile_service
from app.services import resume_templates
from app.services.quota import consume_quota, quota_mode, resume_free_payload
from app.services.resume_templates import ResumeTemplate
from app.utils.context import iso_now, utcnow

logger = logging.getLogger("app.resume")

# 任务仍占用「活动」名额的状态：同一用户同一时间只允许 1 个排队/执行中的任务
ACTIVE_TASK_STATUSES = ("QUEUED", "PROCESSING")

# 全局编译并发闸门：单进程内有效（公测强制单 worker）；换共享队列后由队列服务控并发。
# 按事件循环懒加载，兼容测试每个用例新建 event loop。
_COMPILE_SEMAPHORE: asyncio.Semaphore | None = None
_COMPILE_SEMAPHORE_LOOP: asyncio.AbstractEventLoop | None = None
_COMPILE_SEMAPHORE_LIMIT: int | None = None


def _compile_semaphore() -> asyncio.Semaphore:
    global _COMPILE_SEMAPHORE, _COMPILE_SEMAPHORE_LOOP, _COMPILE_SEMAPHORE_LIMIT
    loop = asyncio.get_running_loop()
    limit = max(1, int(settings.resume_compile_max_concurrency))
    if (
        _COMPILE_SEMAPHORE is None
        or _COMPILE_SEMAPHORE_LOOP is not loop
        or limit != _COMPILE_SEMAPHORE_LIMIT
    ):
        _COMPILE_SEMAPHORE = asyncio.Semaphore(limit)
        _COMPILE_SEMAPHORE_LOOP = loop
        _COMPILE_SEMAPHORE_LIMIT = limit
    return _COMPILE_SEMAPHORE


# 创建任务准入锁：单 worker 内串行化「查活动任务 → 查队列 → 插入 → 扣额度」，
# 避免同用户并发提交插入两个活动任务、或并发请求同时通过队列上限检查。
_ADMISSION_LOCK: asyncio.Lock | None = None
_ADMISSION_LOCK_LOOP: asyncio.AbstractEventLoop | None = None


def _admission_lock() -> asyncio.Lock:
    global _ADMISSION_LOCK, _ADMISSION_LOCK_LOOP
    loop = asyncio.get_running_loop()
    if _ADMISSION_LOCK is None or _ADMISSION_LOCK_LOOP is not loop:
        _ADMISSION_LOCK = asyncio.Lock()
        _ADMISSION_LOCK_LOOP = loop
    return _ADMISSION_LOCK


BACKEND_ROOT = Path(__file__).resolve().parents[2]


def storage_root() -> Path:
    root = Path(settings.artifact_storage_dir)
    if not root.is_absolute():
        root = BACKEND_ROOT / root
    return root


def resolve_object_key(object_key: str) -> Path:
    """把相对 object_key 解析到存储根下，并防止越界。"""
    root = storage_root().resolve()
    target = (root / object_key).resolve()
    if root not in target.parents and target != root:
        raise ApiError(10002, "产物文件不存在")
    return target


_PHOTO_SUFFIXES = {".png", ".jpg", ".jpeg"}


def _resolve_avatar(user: User) -> Path | None:
    """解析头像文件：只认存储根下的本地图片，外链 URL / 越界路径一律忽略。

    本期没有文件上传链路，`avatar_url` 存的是对象键；接入对象存储后应先把图片
    下载到存储根，再复用这套越界校验。拿不到照片时简历照常生成，右侧留空。
    """
    raw = (getattr(user, "avatar_url", None) or "").strip()
    if not raw or "://" in raw:
        return None
    root = storage_root().resolve()
    try:
        candidate = (root / raw).resolve()
    except OSError:
        return None
    if root not in candidate.parents and candidate != root:
        return None
    if candidate.suffix.lower() not in _PHOTO_SUFFIXES or not candidate.is_file():
        return None
    return candidate


def _photo_filename(photo_path: Path) -> str:
    return f"photo{photo_path.suffix.lower()}"


def _tex_escape(value: object) -> str:
    text = "" if value is None else str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def _degree_label(degree: str | None) -> str:
    return {
        "ASSOCIATE": "专科",
        "BACHELOR": "本科",
        "MASTER": "硕士",
        "DOCTOR": "博士",
    }.get(degree or "", degree or "")


_SKILL_LEVEL_LABELS = {
    "ADVANCED": "熟练",
    "INTERMEDIATE": "掌握",
    "BEGINNER": "了解",
}


def _skill_level_label(level: str | None) -> str:
    """仅渲染层中文化；数据库与接口仍存英文枚举，未知值原样保留。"""
    return _SKILL_LEVEL_LABELS.get(level or "", level or "")


# 技能表没有分类字段，按名称前缀归类；未命中的统一进“其它开发技能”。
# 前缀只对长度 >= 3 的关键词生效，避免 Go / C / R 这类短名误吞 Django、Redis 等。
_SKILL_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "语言技能",
        (
            "python",
            "java",
            "javascript",
            "typescript",
            "html",
            "css",
            "c++",
            "c#",
            "objectivec",
            "golang",
            "rust",
            "php",
            "ruby",
            "swift",
            "kotlin",
            "scala",
            "dart",
            "matlab",
            "perl",
            "lua",
            "shell",
            "bash",
            "zsh",
            "powershell",
            "haskell",
            "elixir",
            "erlang",
            "julia",
            "fortran",
            "cobol",
            "groovy",
            "clojure",
            "solidity",
            "verilog",
            "vhdl",
            "assembly",
            "visualbasic",
            "delphi",
            "pascal",
            "prolog",
            "lisp",
            "scheme",
            "ocaml",
            "go",
            "c",
            "r",
        ),
    ),
    (
        "框架技能",
        (
            "fastapi",
            "flask",
            "django",
            "tornado",
            "sanic",
            "starlette",
            "vue",
            "react",
            "angular",
            "svelte",
            "next",
            "nuxt",
            "node",
            "express",
            "koa",
            "nestjs",
            "spring",
            "mybatis",
            "hibernate",
            "dubbo",
            "grpc",
            "langchain",
            "langgraph",
            "llamaindex",
            "pytorch",
            "tensorflow",
            "keras",
            "scikitlearn",
            "pandas",
            "scrapy",
            "selenium",
            "playwright",
            "pytest",
            "jest",
            "vitest",
            "jquery",
            "bootstrap",
            "tailwind",
            "taro",
            "uniapp",
            "electron",
            "pyqt",
            "pyside",
            "dotnet",
            "aspnet",
            "laravel",
            "rails",
        ),
    ),
    (
        "数据库技能",
        (
            "mysql",
            "mariadb",
            "postgres",
            "pgsql",
            "sqlite",
            "sqlserver",
            "mssql",
            "oracle",
            "mongodb",
            "mongo",
            "redis",
            "elasticsearch",
            "clickhouse",
            "hbase",
            "cassandra",
            "neo4j",
            "memcached",
            "tidb",
            "gaussdb",
            "dynamodb",
            "milvus",
            "pinecone",
            "chroma",
            "qdrant",
            "weaviate",
            "influxdb",
            "hive",
            "doris",
            "presto",
            "trino",
            "solr",
            "sql",
        ),
    ),
)
_SKILL_OTHER_CATEGORY = "其它开发技能"

# 渲染层归一：技能名自带分类前缀（如「语言技能: Python」）时剥掉，库内原始数据不动。
# 覆盖简历使用的四类写法，并兼容「其他/其它」；允许前后空格与中英文冒号。
_SKILL_CATEGORY_PREFIXES = tuple(category for category, _ in _SKILL_CATEGORY_KEYWORDS) + (
    _SKILL_OTHER_CATEGORY,
    "其他开发技能",
)
_SKILL_CATEGORY_PREFIX_RE = re.compile(
    r"^\s*(?:"
    + "|".join(re.escape(prefix) for prefix in _SKILL_CATEGORY_PREFIXES)
    + r")\s*[:：]\s*"
)


def _strip_skill_category_prefix(name: str) -> str:
    stripped = _SKILL_CATEGORY_PREFIX_RE.sub("", name, count=1).strip()
    # 只剩前缀时回退原值，避免输出空白行
    return stripped or name


def _normalize_skill_name(name: str) -> str:
    return re.sub(r"[^a-z0-9+#]", "", name.lower())


def _skill_category(name: str) -> str:
    token = _normalize_skill_name(name)
    if not token:
        return _SKILL_OTHER_CATEGORY
    for category, keywords in _SKILL_CATEGORY_KEYWORDS:
        for keyword in keywords:
            if token == keyword or (len(keyword) >= 3 and token.startswith(keyword)):
                return category
    return _SKILL_OTHER_CATEGORY


def _group_skills(skills: list[dict]) -> list[tuple[str, list[str]]]:
    buckets: dict[str, list[str]] = {category: [] for category, _ in _SKILL_CATEGORY_KEYWORDS}
    buckets[_SKILL_OTHER_CATEGORY] = []
    for item in skills:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        name = _strip_skill_category_prefix(name)
        label = _skill_level_label(item.get("level"))
        text = _tex_escape(name)
        if label:
            text = f"{text}（{_tex_escape(label)}）"
        buckets[_skill_category(name)].append(text)
    return [(category, entries) for category, entries in buckets.items() if entries]


def _skills_tex(skills: list[dict]) -> list[str]:
    """一条一行：左侧分类前缀固定宽度，右侧内容换行后悬挂对齐到内容列。"""
    lines = [
        r"{\setlength{\tabcolsep}{0pt}\renewcommand{\arraystretch}{1.25}",
        r"\begin{tabular}{@{}p{2.9cm}p{\dimexpr\linewidth-2.9cm\relax}@{}}",
    ]
    for category, entries in _group_skills(skills):
        lines.append(f"{category} & {'、'.join(entries)} \\\\")
    lines.append(r"\end{tabular}}")
    return lines


def _date_range(start: str, end: str | None, is_current: bool = False) -> str:
    return f"{start} – {'至今' if is_current or not end else end}"


def _build_tex(
    user: User,
    profile: dict,
    educations: list[dict],
    projects: list[dict],
    target_title: str | None,
    template: ResumeTemplate,
    photo_name: str | None = None,
) -> str:
    name = profile.get("real_name") or user.nickname
    school = profile.get("school") or ""
    major = profile.get("major") or ""
    degree = _degree_label(profile.get("degree"))
    city = profile.get("city") or ""

    if settings.latex_cjk_font_path:
        font_line = (
            f"\\setCJKmainfont[Path={{{settings.latex_cjk_font_path}}}]"
            f"{{{settings.latex_cjk_font_name}}}"
        )
    else:
        font_line = f"\\setCJKmainfont{{{settings.latex_cjk_font_name}}}"

    lines: list[str] = [
        f"\\documentclass[{template.font_size}]{{article}}",
        f"\\usepackage[a4paper,margin={template.margin_cm}]{{geometry}}",
        r"\usepackage{xeCJK}",
        r"\usepackage{enumitem}",
        r"\usepackage[hidelinks]{hyperref}",
        r"\usepackage{multicol}",
        r"\usepackage{graphicx}",
        font_line,
        r"\setlength{\parindent}{0pt}",
        f"\\linespread{{{template.line_spread}}}",
        r"\setlist[itemize]{leftmargin=1.2em,itemsep=2pt,topsep=2pt}",
        r"\pagestyle{empty}",
        r"\begin{document}",
        r"\begin{minipage}[t]{\dimexpr\linewidth-3.0cm\relax}",
        r"\vspace{0pt}",
        f"{{\\LARGE\\bfseries {_tex_escape(name)}}}\\\\[4pt]",
    ]
    headline = " · ".join(item for item in (school, major, degree, city) if item)
    if headline:
        lines.append(f"{_tex_escape(headline)}\\\\[2pt]")
    if target_title:
        lines.append(f"求职意向：{_tex_escape(target_title)}\\\\")
    lines += [
        r"\end{minipage}\hfill",
        r"\begin{minipage}[t]{2.8cm}",
        r"\vspace{0pt}",
    ]
    if photo_name:
        lines += [
            r"\raggedleft",
            f"\\includegraphics[width=2.5cm,height=3.5cm,keepaspectratio]{{{photo_name}}}",
        ]
    else:
        # 无照片时右侧只留空白，不画占位框、不写“照片”
        lines.append(r"\mbox{}")
    lines += [r"\end{minipage}\par"]
    if template.columns == 2:
        lines.append(r"\begin{multicols}{2}")

    def _section(title: str) -> list[str]:
        if template.ruled_sections:
            return [f"\\section*{{{title}}}", r"\hrule\vspace{4pt}"]
        return [f"\\section*{{{title}}}", r"\vspace{2pt}"]

    if educations:
        lines += _section("教育经历")
        for item in educations:
            period = _tex_escape(
                _date_range(item["start_date"], item["end_date"], item["is_current"])
            )
            lines.append(
                f"\\textbf{{{_tex_escape(item['school'])}}}\\hfill {period}\\\\"
            )
            detail = " · ".join(
                value
                for value in (
                    _tex_escape(item["major"]),
                    _degree_label(item["degree"]),
                    f"GPA {item['gpa']}" if item.get("gpa") is not None else "",
                )
                if value
            )
            lines.append(f"{detail}\\\\[4pt]")
            if item.get("description"):
                lines.append(f"{_tex_escape(item['description'])}\\\\[4pt]")

    if projects:
        lines += _section("项目经历")
        for item in projects:
            lines.append(
                f"\\textbf{{{_tex_escape(item['name'])}}} \\hfill "
                f"{_tex_escape(_date_range(item['start_date'], item['end_date']))}\\\\"
            )
            if item.get("role"):
                lines.append(f"角色：{_tex_escape(item['role'])}\\\\")
            if item.get("description"):
                lines.append(f"{_tex_escape(item['description'])}\\\\")
            if item.get("tech_stack"):
                lines.append(
                    f"技术栈：{_tex_escape('、'.join(item['tech_stack']))}\\\\"
                )
            highlights = item.get("highlights") or []
            if highlights:
                lines.append(r"\begin{itemize}")
                lines += [f"\\item {_tex_escape(point)}" for point in highlights]
                lines.append(r"\end{itemize}")
            lines.append(r"\vspace{4pt}")

    skills = profile.get("skills") or []
    if skills:
        lines += _section("技能")
        lines += _skills_tex(skills)

    if template.columns == 2:
        lines.append(r"\end{multicols}")
    lines.append(r"\end{document}")
    return "\n".join(lines)


class ResumeCompileError(RuntimeError):
    """编译失败：带可读错误码与文案，对外不回传 stderr / 编译日志原文。"""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        line: int | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.retryable = retryable
        self.line = line
        super().__init__(message)


class ResumeCompileTimeout(ResumeCompileError):
    """编译超时：单独状态 TIMEOUT，便于前端区分重试策略。"""

    def __init__(self, timeout_seconds: int) -> None:
        super().__init__(
            "LATEX_TIMEOUT",
            f"简历编译超时（{timeout_seconds}s），请稍后重试",
            retryable=True,
        )


_FONT_ERROR_MARKERS = (
    "fontspec error",
    "cannot be found",
    "not loadable",
    "missing font",
    "! font",
)
_LOG_LINE_PATTERN = re.compile(r"(?:^|\n)l\.(\d+)")


def _analyse_log(
    workdir: Path, *, stem: str = "resume", doc_label: str = "简历"
) -> ResumeCompileError:
    """把编译日志翻译成可读错误；只保留错误码与行号，不保存日志原文。"""
    log_path = workdir / f"{stem}.log"
    text = ""
    if log_path.exists():
        try:
            text = log_path.read_text(encoding="utf-8", errors="ignore")[:20000]
        except OSError:
            text = ""
    if any(marker in text.lower() for marker in _FONT_ERROR_MARKERS):
        return ResumeCompileError(
            "LATEX_FONT_MISSING", "缺少所需字体，请联系管理员补齐字体后重试"
        )
    tex_pattern = re.compile(rf"{re.escape(stem)}\.tex:(\d+)")
    match = tex_pattern.search(text) or _LOG_LINE_PATTERN.search(text)
    if match:
        line = int(match.group(1))
        return ResumeCompileError(
            "LATEX_SYNTAX_ERROR",
            f"{doc_label}内容存在 LaTeX 语法错误（第 {line} 行），请检查填写内容",
            line=line,
        )
    return ResumeCompileError(
        "LATEX_COMPILE_FAILED", f"{doc_label}编译失败，请稍后重试", retryable=True
    )


def _compiler_command() -> list[str] | None:
    """解析编译命令：支持绝对路径（含测试用伪 lualatex 脚本）或 PATH 中的可执行名。"""
    configured = (settings.latex_engine or "").strip()
    if not configured:
        return None
    path = Path(configured)
    if path.is_absolute() or os.sep in configured:
        if not path.is_file():
            return None
        if path.suffix.lower() == ".py":
            return [sys.executable, str(path)]
        return [str(path)]
    found = shutil.which(configured)
    return [found] if found else None


def _run_latex(workdir: Path, *, stem: str = "resume", doc_label: str = "简历") -> None:
    """编译 `<stem>.tex`；报告导出复用同一链路，只切换文件名与文案。"""
    command = _compiler_command()
    if command is None:
        raise ResumeCompileError(
            "LATEX_ENGINE_MISSING", "服务器未安装 LaTeX 编译器，请联系管理员"
        )
    try:
        result = subprocess.run(  # noqa: S603 - 固定参数列表，无 shell，无用户输入
            [*command, "-interaction=nonstopmode", "-halt-on-error", f"{stem}.tex"],
            cwd=workdir,
            capture_output=True,
            timeout=settings.latex_compile_timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ResumeCompileTimeout(settings.latex_compile_timeout_seconds) from exc
    if result.returncode != 0 or not (workdir / f"{stem}.pdf").exists():
        raise _analyse_log(workdir, stem=stem, doc_label=doc_label)
    for suffix in (".aux", ".log", ".out", ".toc"):
        (workdir / f"{stem}{suffix}").unlink(missing_ok=True)


def _artifact_meta(path: Path) -> tuple[int, str]:
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def _render_files(task_id: str, tex: str, photo_path: Path | None = None) -> list[dict]:
    workdir = storage_root() / "resumes" / task_id
    workdir.mkdir(parents=True, exist_ok=True)
    if photo_path is not None:
        try:
            shutil.copyfile(photo_path, workdir / _photo_filename(photo_path))
        except OSError as exc:
            shutil.rmtree(workdir, ignore_errors=True)
            raise ResumeCompileError(
                "RESUME_PHOTO_MISSING", "照片文件读取失败，请重新上传后重试"
            ) from exc
    tex_path = workdir / "resume.tex"
    tex_path.write_text(tex, encoding="utf-8")
    try:
        _run_latex(workdir)
    except ResumeCompileError:
        # 失败清理临时目录，避免残留半成品占用磁盘
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    pdf_path = workdir / "resume.pdf"
    if not pdf_path.exists():
        shutil.rmtree(workdir, ignore_errors=True)
        raise ResumeCompileError("LATEX_COMPILE_FAILED", "简历编译失败，请稍后重试", retryable=True)

    pdf_size, pdf_hash = _artifact_meta(pdf_path)
    tex_size, tex_hash = _artifact_meta(tex_path)
    return [
        {
            "file_type": "PDF",
            "object_key": f"resumes/{task_id}/resume.pdf",
            "mime_type": "application/pdf",
            "size_bytes": pdf_size,
            "sha256": pdf_hash,
        },
        {
            "file_type": "TEX",
            "object_key": f"resumes/{task_id}/resume.tex",
            "mime_type": "application/x-tex",
            "size_bytes": tex_size,
            "sha256": tex_hash,
        },
    ]


def _task_dict(task: ResumeTask, artifacts: list[ResumeArtifact]) -> dict:
    return {
        "task_id": task.id,
        "status": task.status,
        "title": task.title,
        "template": task.template,
        "target_job_id": task.target_job_id,
        "error": task.error,
        "created_at": iso_now(task.created_at),
        "completed_at": iso_now(task.completed_at) if task.completed_at else None,
        "artifacts": [
            {
                "file_type": item.file_type,
                "mime_type": item.mime_type,
                "size_bytes": item.size_bytes,
                "sha256": item.sha256,
                "download_url": (
                    f"{settings.api_v1_prefix}/resumes/{task.id}"
                    f"/files/{item.file_type.lower()}"
                ),
            }
            for item in artifacts
        ],
    }


async def _artifacts(db: AsyncSession, task_id: str) -> list[ResumeArtifact]:
    return list(
        (
            await db.scalars(
                select(ResumeArtifact)
                .where(ResumeArtifact.task_id == task_id)
                .order_by(ResumeArtifact.file_type)
            )
        ).all()
    )


async def get_task(db: AsyncSession, user_id: str, task_id: str) -> dict:
    task = await db.scalar(
        select(ResumeTask).where(ResumeTask.id == task_id, ResumeTask.user_id == user_id)
    )
    if task is None:
        raise ApiError(10002, "简历任务不存在")
    return _task_dict(task, await _artifacts(db, task.id))


async def get_artifact(
    db: AsyncSession,
    user_id: str,
    task_id: str,
    file_type: str,
) -> tuple[Path, ResumeArtifact]:
    task = await db.scalar(
        select(ResumeTask).where(ResumeTask.id == task_id, ResumeTask.user_id == user_id)
    )
    if task is None:
        raise ApiError(10002, "简历任务不存在")
    if task.status != "SUCCEEDED":
        raise ApiError(10003, "简历尚未生成完成")
    artifact = await db.scalar(
        select(ResumeArtifact).where(
            ResumeArtifact.task_id == task.id,
            ResumeArtifact.file_type == file_type,
        )
    )
    if artifact is None:
        raise ApiError(10002, "产物不存在")
    path = resolve_object_key(artifact.object_key)
    if not path.is_file():
        raise ApiError(10002, "产物文件不存在")
    return path, artifact


def _same_payload(task: ResumeTask, payload: ResumeCreate) -> bool:
    """请求内容是否与已有任务一致（幂等复用 / 同用户去重共用判定）。"""
    return (
        task.title == payload.title
        and (task.target_job_id or None) == (payload.target_job_id or None)
        and task.template == payload.template_id
    )


async def create_task(
    db: AsyncSession,
    user: User,
    payload: ResumeCreate,
    idempotency_key: str,
) -> tuple[ResumeTask, bool]:
    """创建排队任务并扣额度；编译由调用方调度 `run_task` 异步执行。

    去重与排队规则：
    1. 同一 `Idempotency-Key`：同参返回原任务，不同参返回 10005；
    2. 同一用户已有 QUEUED/PROCESSING 任务：同参直接复用原任务（不重复扣额度），
       不同参返回 50007（409），避免用户同时排多个任务；
    3. 全局 QUEUED 任务数达到 `RESUME_QUEUE_MAX_PENDING` 时返回 50006（503），
       不静默接受后无限等待。
    """
    # 单 worker 内串行化准入检查与插入，避免并发提交绕过「同用户单任务 / 队列上限」
    async with _admission_lock():
        existing = await db.scalar(
            select(ResumeTask).where(
                ResumeTask.user_id == user.id,
                ResumeTask.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if not _same_payload(existing, payload):
                raise ApiError(10005)
            return existing, False

        template = resume_templates.get_template(payload.template_id)
        if template is None:
            raise ApiError(10001, "简历模板不存在")

        if payload.target_job_id:
            target_title = await db.scalar(
                select(Job.title).where(
                    Job.id == payload.target_job_id, Job.status == "PUBLISHED"
                )
            )
            if target_title is None:
                raise ApiError(40001)

        # 同一用户同一时间只允许 1 个排队/执行中的任务
        active = await db.scalar(
            select(ResumeTask)
            .where(
                ResumeTask.user_id == user.id,
                ResumeTask.status.in_(ACTIVE_TASK_STATUSES),
            )
            .order_by(ResumeTask.created_at.desc())
            .limit(1)
        )
        if active is not None:
            if _same_payload(active, payload):
                return active, False
            raise ApiError(50007)

        # 全局排队上限：超过后明确拒绝，避免请求被静默挂起
        queued_count = (
            await db.scalar(
                select(func.count())
                .select_from(ResumeTask)
                .where(ResumeTask.status == "QUEUED")
            )
        ) or 0
        if queued_count >= settings.resume_queue_max_pending:
            raise ApiError(50006, headers={"Retry-After": "30"})

        task = ResumeTask(
            user_id=user.id,
            status="QUEUED",
            title=payload.title,
            template=template.template_id,
            target_job_id=payload.target_job_id,
            idempotency_key=idempotency_key,
        )
        db.add(task)
        await db.flush()

        await consume_quota(
            db,
            user,
            insufficient_message="简历生成额度已用完，请稍后重试",
            # 免费窗口只作用于简历生成，报告等其他场景不受影响
            apply_resume_free_window=True,
        )
        await db.commit()
        await db.refresh(task)
        await db.refresh(user)
        return task, True


async def _fail_task(db: AsyncSession, task: ResumeTask, error: dict) -> None:
    task.status = "TIMEOUT" if error.get("code") == "LATEX_TIMEOUT" else "FAILED"
    task.error = error
    task.completed_at = utcnow()
    await db.commit()


async def recover_interrupted_tasks() -> int:
    """启动兜底：进程重启后残留的 QUEUED/PROCESSING 不会再被执行，标记为可重试失败。

    BackgroundTasks 在进程内执行，重启即丢失；换真队列（带 lease/ack）后可删除本函数。
    """
    async with db_session.session_scope() as db:
        result = await db.execute(
            update(ResumeTask)
            .where(ResumeTask.status.in_(("QUEUED", "PROCESSING")))
            .values(
                status="FAILED",
                error={
                    "code": "RESUME_TASK_INTERRUPTED",
                    "message": "服务重启导致任务中断，请重新提交",
                    "retryable": True,
                },
                completed_at=utcnow(),
            )
        )
        await db.commit()
    count = result.rowcount or 0
    if count:
        logger.warning("resume: %s 个残留任务已标记为失败（服务重启）", count)
    return count


async def _mark_queue_timeout(task_id: str) -> None:
    """排队等待超时：仅当任务仍是 QUEUED 时标记为可重试失败，避免覆盖已开始的任务。"""
    async with db_session.session_scope() as db:
        task = await db.get(ResumeTask, task_id)
        if task is None or task.status != "QUEUED":
            return
        await _fail_task(
            db,
            task,
            {
                "code": "RESUME_QUEUE_TIMEOUT",
                "message": "简历生成排队等待超时，请稍后重试",
                "retryable": True,
            },
        )


async def run_task(task_id: str) -> None:
    """后台执行编译：排队等并发槽位 → QUEUED → PROCESSING → SUCCEEDED / FAILED / TIMEOUT。

    使用独立会话（BackgroundTasks 在响应返回后执行，请求会话已关闭）。
    - 只有真正拿到全局并发槽位后才置 PROCESSING，前端据此区分「排队中 / 生成中」；
    - 等待超过 `RESUME_QUEUE_MAX_WAIT_SECONDS` 标记 FAILED（RESUME_QUEUE_TIMEOUT），
      不会静默卡死；
    - 任务状态不是 QUEUED 时直接返回，重复调度不会重复扣额度或覆盖结果。
    """
    # 先读取任务与排队截止时间，随后立刻释放数据库会话，避免等待期间占用连接
    async with db_session.session_scope() as db:
        task = await db.get(ResumeTask, task_id)
        if task is None or task.status != "QUEUED":
            return
        deadline = task.created_at + timedelta(
            seconds=settings.resume_queue_max_wait_seconds
        )

    remaining = (deadline - utcnow()).total_seconds()
    if remaining <= 0:
        await _mark_queue_timeout(task_id)
        return

    semaphore = _compile_semaphore()
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=remaining)
    except TimeoutError:
        await _mark_queue_timeout(task_id)
        return

    try:
        async with db_session.session_scope() as db:
            task = await db.get(ResumeTask, task_id)
            if task is None or task.status != "QUEUED":
                return

            task.status = "PROCESSING"
            await db.commit()

            user = await db.get(User, task.user_id)
            if user is None:
                await _fail_task(
                    db,
                    task,
                    {
                        "code": "RESUME_USER_MISSING",
                        "message": "用户不存在，无法生成简历",
                        "retryable": False,
                    },
                )
                return

            try:
                target_title: str | None = None
                if task.target_job_id:
                    target_title = await db.scalar(
                        select(Job.title).where(Job.id == task.target_job_id)
                    )
                profile = await profile_service.serialize_profile(db, user)
                educations = await profile_service.list_educations(db, user.id)
                projects = await profile_service.list_projects(db, user.id)
                template = resume_templates.get_template(task.template)
                if template is None:
                    template = resume_templates.get_template("classic")
                assert template is not None
                photo = _resolve_avatar(user)
                tex = _build_tex(
                    user,
                    profile,
                    educations,
                    projects,
                    target_title,
                    template,
                    photo_name=_photo_filename(photo) if photo else None,
                )
                # 编译是阻塞子进程，放到线程池，避免占用事件循环
                files = await asyncio.to_thread(_render_files, task.id, tex, photo)
            except ResumeCompileTimeout as exc:
                await _fail_task(
                    db,
                    task,
                    {
                        "code": exc.code,
                        "message": exc.message,
                        "retryable": True,
                    },
                )
                return
            except ResumeCompileError as exc:
                await _fail_task(
                    db,
                    task,
                    {
                        "code": exc.code,
                        "message": exc.message,
                        "retryable": exc.retryable,
                        **({"line": exc.line} if exc.line is not None else {}),
                    },
                )
                return
            except Exception:  # noqa: BLE001 - 兜底不把堆栈或简历正文返回给前端
                logger.exception("resume task failed task_id=%s", task.id)
                await _fail_task(
                    db,
                    task,
                    {
                        "code": "RESUME_GENERATION_FAILED",
                        "message": "简历生成失败，请稍后重试",
                        "retryable": True,
                    },
                )
                return

            now = utcnow()
            for meta in files:
                db.add(ResumeArtifact(task_id=task.id, created_at=now, **meta))
            task.status = "SUCCEEDED"
            task.completed_at = now
            await db.commit()
    finally:
        # 无论成功、失败、提前返回都必须归还全局并发槽位
        semaphore.release()


def serialize_created(task: ResumeTask, user: User) -> dict:
    return {
        "task_id": task.id,
        "status": task.status,
        "poll_url": f"{settings.api_v1_prefix}/resumes/{task.id}",
        "quota_remaining": user.quota_remaining,
        # 免费窗口期内前端按 resume_quota_mode 展示「新人免费」，不要显示「已消耗 N 次」
        "resume_quota_mode": quota_mode(user),
        "resume_free": resume_free_payload(user),
    }
