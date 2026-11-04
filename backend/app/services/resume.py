"""简历生成服务：读取画像 → 渲染 LaTeX → 编译 PDF → 落产物。

MVP 实现边界（甲方口径：首版最简、但必须真实产出文件）：
- 任务化接口：创建任务 → 状态查询 → 下载 PDF/.tex；
- 当前编译在创建请求内同步完成（`TODO(P1)`：迁移到队列/后台 worker，
  避免占用 Web worker 进程；CloudBase 需在带 TeX Live 的容器或独立编译服务中执行）；
- 产物元数据入库，文件落 `artifact_storage_dir`；数据库只存相对 object_key，
  上线切 COS 时把 `store_files` 换成 COS SDK 即可，表结构不变。

安全：
- 文件名与路径由服务端固定，不拼接用户输入，避免路径穿越；
- 编译使用参数列表调用（无 shell），超时强杀；错误只返回通用文案，不记录正文。
"""

from __future__ import annotations

import asyncio
import hashlib
import shutil
import subprocess
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import (
    Job,
    ResumeArtifact,
    ResumeTask,
    User,
)
from app.schemas.resume import ResumeCreate
from app.services import profile as profile_service
from app.services.quota import consume_quota
from app.utils.context import iso_now, utcnow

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


def _date_range(start: str, end: str | None, is_current: bool = False) -> str:
    return f"{start} – {'至今' if is_current or not end else end}"


def _build_tex(
    user: User,
    profile: dict,
    educations: list[dict],
    projects: list[dict],
    target_title: str | None,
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
        r"\documentclass[11pt]{article}",
        r"\usepackage[a4paper,margin=1.8cm]{geometry}",
        r"\usepackage{xeCJK}",
        r"\usepackage{enumitem}",
        r"\usepackage[hidelinks]{hyperref}",
        font_line,
        r"\setlength{\parindent}{0pt}",
        r"\setlist[itemize]{leftmargin=1.2em,itemsep=2pt,topsep=2pt}",
        r"\pagestyle{empty}",
        r"\begin{document}",
        r"\begin{center}",
        f"{{\\LARGE\\bfseries {_tex_escape(name)}}}\\\\[4pt]",
    ]
    headline = " · ".join(item for item in (school, major, degree, city) if item)
    if headline:
        lines.append(f"{_tex_escape(headline)}\\\\[2pt]")
    if target_title:
        lines.append(f"求职意向：{_tex_escape(target_title)}\\\\")
    lines.append(r"\end{center}")

    if educations:
        lines += [r"\section*{教育经历}", r"\hrule\vspace{4pt}"]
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
        lines += [r"\section*{项目经历}", r"\hrule\vspace{4pt}"]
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
        lines += [r"\section*{技能}", r"\hrule\vspace{4pt}"]
        lines.append(
            _tex_escape("、".join(f"{item['name']}（{item['level']}）" for item in skills))
        )

    lines.append(r"\end{document}")
    return "\n".join(lines)


class ResumeCompileError(RuntimeError):
    """编译失败：对外只暴露通用文案，日志不落简历正文。"""


def _run_latex(workdir: Path) -> None:
    engine = shutil.which(settings.latex_engine)
    if engine is None:
        raise ResumeCompileError("latex_engine_missing")
    try:
        result = subprocess.run(  # noqa: S603 - 固定命令与参数，无用户输入
            [engine, "-interaction=nonstopmode", "-halt-on-error", "resume.tex"],
            cwd=workdir,
            capture_output=True,
            timeout=settings.latex_compile_timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ResumeCompileError("latex_timeout") from exc
    if result.returncode != 0 or not (workdir / "resume.pdf").exists():
        raise ResumeCompileError("latex_failed")
    for suffix in (".aux", ".log", ".out", ".toc"):
        (workdir / f"resume{suffix}").unlink(missing_ok=True)


def _artifact_meta(path: Path) -> tuple[int, str]:
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def _render_files(task_id: str, tex: str) -> list[dict]:
    workdir = storage_root() / "resumes" / task_id
    workdir.mkdir(parents=True, exist_ok=True)
    tex_path = workdir / "resume.tex"
    tex_path.write_text(tex, encoding="utf-8")
    _run_latex(workdir)
    pdf_path = workdir / "resume.pdf"
    if not pdf_path.exists():
        raise ResumeCompileError("latex_no_pdf")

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


async def create_task(
    db: AsyncSession,
    user: User,
    payload: ResumeCreate,
    idempotency_key: str,
) -> tuple[ResumeTask, bool]:
    """创建并（MVP 同步）执行任务；返回 (任务, 是否新建)。"""
    existing = await db.scalar(
        select(ResumeTask).where(
            ResumeTask.user_id == user.id,
            ResumeTask.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        if existing.title != payload.title or (existing.target_job_id or None) != (
            payload.target_job_id or None
        ):
            raise ApiError(10005)
        return existing, False

    target_title: str | None = None
    if payload.target_job_id:
        target_title = await db.scalar(
            select(Job.title).where(Job.id == payload.target_job_id, Job.status == "PUBLISHED")
        )
        if target_title is None:
            raise ApiError(40001)

    task = ResumeTask(
        user_id=user.id,
        status="PENDING",
        title=payload.title,
        target_job_id=payload.target_job_id,
        idempotency_key=idempotency_key,
    )
    db.add(task)
    await db.flush()

    await consume_quota(db, user)
    await db.commit()
    await db.refresh(task)
    await db.refresh(user)

    task.status = "RUNNING"
    await db.commit()

    now = utcnow()
    try:
        profile = await profile_service.serialize_profile(db, user)
        educations = await profile_service.list_educations(db, user.id)
        projects = await profile_service.list_projects(db, user.id)
        tex = _build_tex(user, profile, educations, projects, target_title)
        files = await asyncio.to_thread(_render_files, task.id, tex)
    except ResumeCompileError as exc:
        task.status = "FAILED"
        task.error = {
            "code": "RESUME_COMPILE_FAILED",
            "message": "简历编译失败，请稍后重试",
            "retryable": True,
            "reason": str(exc),
        }
        task.completed_at = now
        await db.commit()
        return task, True
    except Exception:
        task.status = "FAILED"
        task.error = {
            "code": "RESUME_GENERATION_FAILED",
            "message": "简历生成失败，请稍后重试",
            "retryable": True,
        }
        task.completed_at = now
        await db.commit()
        return task, True

    for meta in files:
        db.add(ResumeArtifact(task_id=task.id, created_at=now, **meta))
    task.status = "SUCCEEDED"
    task.completed_at = now
    await db.commit()
    await db.refresh(task)
    return task, True


def serialize_created(task: ResumeTask, user: User) -> dict:
    return {
        "task_id": task.id,
        "status": task.status,
        "poll_url": f"{settings.api_v1_prefix}/resumes/{task.id}",
        "quota_remaining": user.quota_remaining,
    }
