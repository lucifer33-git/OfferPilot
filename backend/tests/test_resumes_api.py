"""简历任务接口：创建、状态、PDF/.tex 下载、幂等、归属。

LaTeX 编译在单测中用假渲染器替代（真实 xelatex 验证见本地启动验证）。
"""

from __future__ import annotations

from pathlib import Path

from httpx import AsyncClient

from app.core.config import settings
from app.services import resume as resume_service

API = "/api/v1/resumes"


def _fake_render(task_id: str, tex: str) -> list[dict]:
    workdir = Path(settings.artifact_storage_dir) / "resumes" / task_id
    workdir.mkdir(parents=True, exist_ok=True)
    tex_path = workdir / "resume.tex"
    pdf_path = workdir / "resume.pdf"
    tex_path.write_text(tex, encoding="utf-8")
    pdf_path.write_bytes(b"%PDF-1.4\n% fake resume\n")
    return [
        {
            "file_type": "PDF",
            "object_key": f"resumes/{task_id}/resume.pdf",
            "mime_type": "application/pdf",
            "size_bytes": pdf_path.stat().st_size,
            "sha256": "a" * 64,
        },
        {
            "file_type": "TEX",
            "object_key": f"resumes/{task_id}/resume.tex",
            "mime_type": "application/x-tex",
            "size_bytes": tex_path.stat().st_size,
            "sha256": "b" * 64,
        },
    ]


async def test_resume_requires_auth(client: AsyncClient):
    response = await client.post(API, json={}, headers={"Idempotency-Key": "resume-key-01"})
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_create_task_and_download_files(
    client: AsyncClient, user_factory, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(resume_service, "_render_files", _fake_render)
    me = await user_factory(phone="13900000060")

    # 无岗位数据时只验证不绑定目标岗位的成功路径
    created = await client.post(
        API,
        json={"title": "我的简历"},
        headers={**me["headers"], "Idempotency-Key": "resume-key-0001"},
    )
    assert created.status_code == 202, created.text
    data = created.json()["data"]
    assert data["status"] == "SUCCEEDED"
    assert data["quota_remaining"] == 9
    task_id = data["task_id"]

    task = await client.get(f"{API}/{task_id}", headers=me["headers"])
    assert task.status_code == 200
    artifacts = task.json()["data"]["task"]["artifacts"]
    assert {item["file_type"] for item in artifacts} == {"PDF", "TEX"}

    pdf = await client.get(f"{API}/{task_id}/files/pdf", headers=me["headers"])
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    tex = await client.get(f"{API}/{task_id}/files/tex", headers=me["headers"])
    assert tex.status_code == 200
    assert "documentclass" in tex.text


async def test_resume_idempotency(client: AsyncClient, user_factory, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(resume_service, "_render_files", _fake_render)
    me = await user_factory(phone="13900000061")
    headers = {**me["headers"], "Idempotency-Key": "resume-key-0002"}

    first = await client.post(API, json={"title": "我的简历"}, headers=headers)
    second = await client.post(API, json={"title": "我的简历"}, headers=headers)
    assert first.status_code == 202 and second.status_code == 202
    assert first.json()["data"]["task_id"] == second.json()["data"]["task_id"]
    assert second.json()["data"]["quota_remaining"] == 9


async def test_resume_requires_idempotency_key(client: AsyncClient, user_factory):
    me = await user_factory(phone="13900000062")
    response = await client.post(API, json={}, headers=me["headers"])
    assert response.status_code == 422


async def test_resume_not_found_for_other_user(
    client: AsyncClient, user_factory, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(resume_service, "_render_files", _fake_render)
    owner = await user_factory(phone="13900000063")
    other = await user_factory(phone="13900000064")
    created = await client.post(
        API,
        json={"title": "我的简历"},
        headers={**owner["headers"], "Idempotency-Key": "resume-key-0003"},
    )
    task_id = created.json()["data"]["task_id"]

    response = await client.get(f"{API}/{task_id}", headers=other["headers"])
    assert response.status_code == 404
    assert response.json()["code"] == 10002


async def test_resume_invalid_file_type(
    client: AsyncClient, user_factory, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(resume_service, "_render_files", _fake_render)
    me = await user_factory(phone="13900000065")
    created = await client.post(
        API,
        json={"title": "我的简历"},
        headers={**me["headers"], "Idempotency-Key": "resume-key-0004"},
    )
    task_id = created.json()["data"]["task_id"]
    response = await client.get(f"{API}/{task_id}/files/docx", headers=me["headers"])
    assert response.status_code == 422
