"""求职报告 PDF 导出：复用简历的 xelatex 链路。

- 编译器、CJK 字体、超时与错误码都走 `app.services.resume`，避免两套渲染逻辑；
- 文件落 `storage/reports/{report_id}/report.pdf`，按需生成并复用；
- 报告正文来自 `reports.content` JSON；导出前只接受 SUCCEEDED 状态；
- 编译失败统一 50003，对外只给可读文案，不回传 LaTeX 日志。
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import Report
from app.services import resume as resume_service
from app.utils.context import iso_now

PDF_FILENAME = "report.pdf"


def _text(value: Any) -> str:
    return resume_service._tex_escape(value)


def _as_items(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if item is not None]
    return [str(value)]


def _section(title: str, lines: list[str]) -> list[str]:
    if not lines:
        return []
    return [f"\\section*{{{_text(title)}}}", *lines]


def build_report_tex(report: Report) -> str:
    """把报告 JSON 渲染成一份可编译的中文 PDF 版式。"""
    content = report.content or {}
    font_line = _font_line()

    lines: list[str] = [
        r"\documentclass[11pt]{article}",
        r"\usepackage[a4paper,margin=2.0cm]{geometry}",
        r"\usepackage{xeCJK}",
        r"\usepackage{enumitem}",
        r"\usepackage[hidelinks]{hyperref}",
        font_line,
        r"\setlength{\parindent}{0pt}",
        r"\linespread{1.25}",
        r"\setlist[itemize]{leftmargin=1.4em,itemsep=2pt,topsep=2pt}",
        r"\pagestyle{empty}",
        r"\begin{document}",
        r"\begin{center}",
        r"{\LARGE\bfseries 求职分析报告}\\[4pt]",
        f"目标岗位：{_text(report.target_job_title or '未指定')}\\\\[2pt]",
        f"匹配度：{_text(report.match_score if report.match_score is not None else '-')}/100"
        f"\\\\[2pt]",
        f"生成时间：{_text(iso_now(report.generated_at) if report.generated_at else '-')}",
        r"\end{center}",
        r"\hrule",
        r"\vspace{8pt}",
    ]

    summary = str(content.get("summary") or "").strip()
    lines += _section("总体结论", [_text(summary)] if summary else [])

    dimensions = content.get("dimensions") or []
    dimension_lines = [
        f"\\item {_text(item.get('name', '-'))}："
        f"{_text(item.get('score', '-'))}/100 —— "
        f"{_text(item.get('comment', ''))}"
        for item in dimensions
        if isinstance(item, dict)
    ]
    lines += _section(
        "能力维度", [r"\begin{itemize}", *dimension_lines, r"\end{itemize}"]
        if dimension_lines
        else []
    )

    gaps = content.get("skill_gaps") or []
    gap_lines = [
        f"\\item {_text(item.get('skill_name', '-'))}："
        f"当前 {_text(item.get('user_level') or '未掌握')}，"
        f"目标 {_text(item.get('required_level', '-'))}，"
        f"优先级 {_text(item.get('priority', '-'))}"
        for item in gaps
        if isinstance(item, dict)
    ]
    lines += _section(
        "技能差距", [r"\begin{itemize}", *gap_lines, r"\end{itemize}"] if gap_lines else []
    )

    jobs = content.get("recommended_jobs") or []
    job_lines = [
        f"\\item {_text(item.get('title', '-'))} · "
        f"{_text(item.get('company_name', '-'))} · "
        f"{_text(item.get('city', '-'))}：{_text(item.get('match_reason', ''))}"
        for item in jobs
        if isinstance(item, dict)
    ]
    lines += _section(
        "推荐岗位", [r"\begin{itemize}", *job_lines, r"\end{itemize}"] if job_lines else []
    )

    plan = content.get("action_plan") or []
    plan_lines: list[str] = []
    for phase in plan:
        if not isinstance(phase, dict):
            continue
        actions = _as_items(phase.get("actions"))
        if not actions:
            continue
        plan_lines.append(f"\\item \\textbf{{{_text(phase.get('phase', '-'))}}}")
        plan_lines.append(r"\begin{itemize}")
        plan_lines.extend(f"\\item {_text(action)}" for action in actions)
        plan_lines.append(r"\end{itemize}")
    lines += _section(
        "行动计划", [r"\begin{itemize}", *plan_lines, r"\end{itemize}"] if plan_lines else []
    )

    salary = content.get("salary_insight") or {}
    if isinstance(salary, dict) and salary.get("sample_size"):
        salary_text = (
            f"{_text(salary.get('city', '-'))}：{_text(salary.get('min', '-'))}–"
            f"{_text(salary.get('max', '-'))} 元/月，中位数 {_text(salary.get('p50', '-'))} 元/月"
            f"（样本 {_text(salary.get('sample_size'))} 条）"
        )
        lines += _section("薪资参考", [_text(salary_text)])

    risks = _as_items(content.get("risk_notes"))
    if risks:
        risk_lines = [f"\\item {_text(item)}" for item in risks]
        lines += _section("风险提示", [r"\begin{itemize}", *risk_lines, r"\end{itemize}"])

    lines.append(r"\end{document}")
    return "\n".join(lines)


def _font_line() -> str:
    if settings.latex_cjk_font_path:
        return (
            f"\\setCJKmainfont[Path={{{settings.latex_cjk_font_path}}}]"
            f"{{{settings.latex_cjk_font_name}}}"
        )
    return f"\\setCJKmainfont{{{settings.latex_cjk_font_name}}}"


def report_pdf_path(report_id: str) -> Path:
    return resume_service.storage_root() / "reports" / report_id / PDF_FILENAME


async def ensure_report_pdf(
    db: AsyncSession, user_id: str, report_id: str
) -> Path:
    """生成（或复用）报告 PDF；仅本人可见，未完成报告返回明确错误。"""
    report = await db.scalar(
        select(Report).where(Report.id == report_id, Report.user_id == user_id)
    )
    if report is None:
        raise ApiError(50001)
    if report.status in {"PENDING", "RUNNING"}:
        raise ApiError(50002, "报告正在生成中，暂不能导出 PDF")
    if report.status != "SUCCEEDED" or not report.content:
        raise ApiError(50003, "报告尚未成功生成，暂不能导出 PDF")

    target = report_pdf_path(report.id)
    if target.is_file() and target.stat().st_size > 0:
        return target

    workdir = target.parent
    workdir.mkdir(parents=True, exist_ok=True)
    tex_path = workdir / "report.tex"
    tex_path.write_text(build_report_tex(report), encoding="utf-8")
    try:
        await asyncio.to_thread(
            resume_service._run_latex, workdir, stem="report", doc_label="报告"
        )
    except resume_service.ResumeCompileTimeout as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise ApiError(
            50003,
            f"报告 PDF 导出超时（{settings.latex_compile_timeout_seconds}s），请稍后重试",
        ) from exc
    except resume_service.ResumeCompileError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        if exc.code == "LATEX_ENGINE_MISSING":
            raise ApiError(50003, "服务器未安装 LaTeX 编译器，暂时无法导出 PDF") from exc
        raise ApiError(50003, f"报告 PDF 导出失败：{exc.message}") from exc

    if not target.is_file() or target.stat().st_size == 0:
        shutil.rmtree(workdir, ignore_errors=True)
        raise ApiError(50003, "报告 PDF 导出失败，请稍后重试")
    tex_path.unlink(missing_ok=True)
    return target


__all__ = ["PDF_FILENAME", "build_report_tex", "ensure_report_pdf", "report_pdf_path"]
