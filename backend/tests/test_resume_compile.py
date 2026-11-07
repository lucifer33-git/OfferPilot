"""LaTeX 编译适配层：绝对路径 + 伪造 lualatex 脚本验证成功 / 失败 / 超时三条路径。

本机不要求安装 TeX Live；真实环境需 slim TeX Live 镜像（约 300MB+），
见 docs/api/20-resume-contract.md。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import settings
from app.services import resume as resume_service

FAKE_SCRIPT = '''
import os
import sys
import time

mode = os.environ.get("FAKE_LATEX_MODE", "success")
if mode == "timeout":
    time.sleep(5)
    sys.exit(0)

log = {
    "font": "! Font \\\\foo cannot be found.\\n",
    "syntax": "resume.tex:12: Undefined control sequence.\\n",
    "fail": "! LaTeX Error: Something went wrong.\\n",
}.get(mode, "")
if log:
    with open("resume.log", "w", encoding="utf-8") as handle:
        handle.write(log)
    sys.exit(1)

with open("resume.pdf", "wb") as handle:
    handle.write(b"%PDF-1.4\\n% fake resume\\n")
sys.exit(0)
'''


@pytest.fixture
def fake_latex(tmp_path: Path, monkeypatch) -> Path:
    script = tmp_path / "fake_lualatex.py"
    script.write_text(FAKE_SCRIPT, encoding="utf-8")
    monkeypatch.setattr(settings, "latex_engine", str(script))
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path / "storage"))
    # Windows 下 python 子进程冷启动可能超过 1s，默认给宽裕值，超时用例单独收紧
    monkeypatch.setattr(settings, "latex_compile_timeout_seconds", 10)
    return script


def _workdir(tmp_path: Path, task_id: str) -> Path:
    return tmp_path / "storage" / "resumes" / task_id


def test_compile_success(fake_latex: Path, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX_MODE", "success")
    metas = resume_service._render_files("task-success", r"\documentclass{article}")

    assert {item["file_type"] for item in metas} == {"PDF", "TEX"}
    workdir = _workdir(tmp_path, "task-success")
    assert (workdir / "resume.pdf").is_file()
    assert (workdir / "resume.tex").is_file()
    # 中间文件在成功后清理
    assert not (workdir / "resume.log").exists()


def test_compile_missing_font(fake_latex: Path, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX_MODE", "font")
    with pytest.raises(resume_service.ResumeCompileError) as exc_info:
        resume_service._render_files("task-font", r"\documentclass{article}")

    assert exc_info.value.code == "LATEX_FONT_MISSING"
    assert "字体" in exc_info.value.message
    assert exc_info.value.retryable is False
    # 失败清理临时目录
    assert not _workdir(tmp_path, "task-font").exists()


def test_compile_syntax_error_reports_line(fake_latex: Path, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX_MODE", "syntax")
    with pytest.raises(resume_service.ResumeCompileError) as exc_info:
        resume_service._render_files("task-syntax", r"\documentclass{article}")

    assert exc_info.value.code == "LATEX_SYNTAX_ERROR"
    assert exc_info.value.line == 12
    assert "第 12 行" in exc_info.value.message
    assert not _workdir(tmp_path, "task-syntax").exists()


def test_compile_timeout(fake_latex: Path, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX_MODE", "timeout")
    monkeypatch.setattr(settings, "latex_compile_timeout_seconds", 1)
    with pytest.raises(resume_service.ResumeCompileTimeout) as exc_info:
        resume_service._render_files("task-timeout", r"\documentclass{article}")

    assert exc_info.value.code == "LATEX_TIMEOUT"
    assert exc_info.value.retryable is True
    assert not _workdir(tmp_path, "task-timeout").exists()


def test_missing_engine_returns_readable_error(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(settings, "latex_engine", str(tmp_path / "not-installed"))
    with pytest.raises(resume_service.ResumeCompileError) as exc_info:
        resume_service._render_files("task-no-engine", r"\documentclass{article}")

    assert exc_info.value.code == "LATEX_ENGINE_MISSING"
    assert "LaTeX" in exc_info.value.message


@pytest.mark.parametrize("template_id", ["classic", "compact", "academic", "cjk"])
def test_build_tex_for_every_template(template_id: str):
    from types import SimpleNamespace

    from app.services import resume_templates

    template = resume_templates.get_template(template_id)
    assert template is not None
    user = SimpleNamespace(nickname="张三")
    profile = {
        "real_name": "张三",
        "school": "上海财经大学",
        "major": "计算机科学与技术",
        "degree": "BACHELOR",
        "city": "上海",
        "skills": [{"name": "Python", "level": "ADVANCED"}],
    }
    tex = resume_service._build_tex(user, profile, [], [], "后端开发工程师", template)

    assert tex.startswith(f"\\documentclass[{template.font_size}]{{article}}")
    assert tex.count(r"\begin{document}") == 1
    assert tex.count(r"\end{document}") == 1
    # 头部改为左对齐 + 右侧照片区，不再整行居中
    assert r"\begin{center}" not in tex
    assert r"\begin{minipage}[t]{\dimexpr\linewidth-3.0cm\relax}" in tex
    assert r"\begin{minipage}[t]{2.8cm}" in tex
    # 无照片时右侧留空，不画占位框、不写“照片”
    assert r"\mbox{}" in tex
    assert "照片" not in tex
    assert r"\includegraphics" not in tex
    if template.columns == 2:
        assert r"\begin{multicols}{2}" in tex
        assert r"\end{multicols}" in tex
    else:
        assert r"\begin{multicols}{2}" not in tex


def test_build_tex_embeds_photo_when_available():
    from types import SimpleNamespace

    from app.services import resume_templates

    template = resume_templates.get_template("classic")
    assert template is not None
    user = SimpleNamespace(nickname="张三")
    profile = {"real_name": "张三", "skills": []}
    tex = resume_service._build_tex(
        user, profile, [], [], None, template, photo_name="photo.jpg"
    )

    assert r"\usepackage{graphicx}" in tex
    assert (
        r"\includegraphics[width=2.5cm,height=3.5cm,keepaspectratio]{photo.jpg}" in tex
    )
    assert r"\mbox{}" not in tex
    assert "照片" not in tex


def test_skills_are_grouped_one_category_per_line():
    from types import SimpleNamespace

    from app.services import resume_templates

    template = resume_templates.get_template("classic")
    assert template is not None
    user = SimpleNamespace(nickname="张三")
    profile = {
        "real_name": "张三",
        "skills": [
            {"name": "Python", "level": "ADVANCED"},
            {"name": "Go", "level": "ADVANCED"},
            {"name": "FastAPI", "level": "INTERMEDIATE"},
            {"name": "Django", "level": "BEGINNER"},
            {"name": "MySQL", "level": "INTERMEDIATE"},
            {"name": "Docker", "level": "BEGINNER"},
        ],
    }
    tex = resume_service._build_tex(user, profile, [], [], None, template)

    # 两列定宽 + 内容列自动换行：分类前缀固定，换行后悬挂对齐
    assert r"\begin{tabular}{@{}p{2.9cm}p{\dimexpr\linewidth-2.9cm\relax}@{}}" in tex
    assert r"语言技能 & Python（熟练）、Go（熟练） \\" in tex
    assert r"框架技能 & FastAPI（掌握）、Django（了解） \\" in tex
    assert r"数据库技能 & MySQL（掌握） \\" in tex
    assert r"其它开发技能 & Docker（了解） \\" in tex


def test_skill_category_prefix_in_name_is_stripped_at_render():
    """库里技能名自带「分类: 内容」前缀时，渲染层剥掉一层，避免重复输出。"""
    from types import SimpleNamespace

    from app.services import resume_templates

    template = resume_templates.get_template("classic")
    assert template is not None
    user = SimpleNamespace(nickname="张三")
    profile = {
        "real_name": "张三",
        "skills": [
            {"name": "语言技能: Python HTML CSS JavaScript", "level": "ADVANCED"},
            {"name": "框架技能：FastAPI Vue LangChain", "level": "INTERMEDIATE"},
            {"name": "数据库技能 ： MySQL8.0 SQLite", "level": "INTERMEDIATE"},
            {"name": "其他开发技能: Git 实现版本控制及协作开发", "level": "BEGINNER"},
            {"name": "Docker", "level": "BEGINNER"},
        ],
    }
    tex = resume_service._build_tex(user, profile, [], [], None, template)

    assert r"语言技能 & Python HTML CSS JavaScript（熟练） \\" in tex
    assert r"框架技能 & FastAPI Vue LangChain（掌握） \\" in tex
    assert r"数据库技能 & MySQL8.0 SQLite（掌握） \\" in tex
    # 无前缀的 Docker 保持原样，与同分类的 Git 条目按原有分隔符拼接
    assert r"其它开发技能 & Git 实现版本控制及协作开发（了解）、Docker（了解） \\" in tex
    for prefix in ("语言技能", "框架技能", "数据库技能", "其它开发技能", "其他开发技能"):
        assert f"{prefix}:" not in tex
        assert f"{prefix}：" not in tex


def test_skill_category_prefix_only_falls_back_to_original():
    assert resume_service._strip_skill_category_prefix("语言技能：") == "语言技能："
    # 宽容匹配前后空格与中英文冒号，只剥一层前缀
    assert resume_service._strip_skill_category_prefix("  其他开发技能 :  Git") == "Git"


def test_resolve_avatar_only_accepts_local_images(tmp_path: Path, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path / "storage"))
    photo = tmp_path / "storage" / "avatars" / "me.jpg"
    photo.parent.mkdir(parents=True)
    photo.write_bytes(b"fake-image")

    assert (
        resume_service._resolve_avatar(SimpleNamespace(avatar_url="avatars/me.jpg"))
        == photo.resolve()
    )
    assert (
        resume_service._resolve_avatar(
            SimpleNamespace(avatar_url="https://cdn.example.com/me.jpg")
        )
        is None
    )
    assert resume_service._resolve_avatar(SimpleNamespace(avatar_url="../me.jpg")) is None
    assert resume_service._resolve_avatar(SimpleNamespace(avatar_url="avatars/me.txt")) is None
    assert resume_service._resolve_avatar(SimpleNamespace(avatar_url=None)) is None


def test_compile_photo_is_copied_into_task_dir(
    fake_latex: Path, tmp_path: Path, monkeypatch
):
    monkeypatch.setenv("FAKE_LATEX_MODE", "success")
    photo = tmp_path / "storage" / "avatars" / "me.png"
    photo.parent.mkdir(parents=True)
    photo.write_bytes(b"fake-image")

    metas = resume_service._render_files(
        "task-photo", r"\documentclass{article}", photo
    )
    assert {item["file_type"] for item in metas} == {"PDF", "TEX"}
    assert (_workdir(tmp_path, "task-photo") / "photo.png").is_file()


@pytest.mark.parametrize("template_id", ["classic", "compact", "academic", "cjk"])
def test_compile_every_template_via_pipeline(
    template_id: str, fake_latex: Path, tmp_path: Path, monkeypatch
):
    from app.services import resume_templates

    template = resume_templates.get_template(template_id)
    assert template is not None
    monkeypatch.setenv("FAKE_LATEX_MODE", "success")
    tex = (
        f"\\documentclass[{template.font_size}]{{article}}\n"
        "\\begin{document}ok\\end{document}"
    )
    metas = resume_service._render_files(f"task-template-{template_id}", tex)
    assert {item["file_type"] for item in metas} == {"PDF", "TEX"}
