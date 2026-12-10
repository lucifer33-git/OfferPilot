"""技能 API：能力清单、三个能力的鉴权、委托与运行状态。"""

from __future__ import annotations

from pathlib import Path

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.models import User, UserRole
from app.services import resume as resume_service
from app.services import skill as skill_service

API = "/api/v1/skill"


async def _set_role(session_factory, user_id: str, role: str) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == user_id))
        user.role = role
        await session.commit()


def _fake_render(task_id: str, tex: str, photo_path: Path | None = None) -> list[dict]:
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


async def test_capabilities_are_public(client: AsyncClient):
    response = await client.get(API)
    assert response.status_code == 200
    data = response.json()["data"]
    assert {item["id"] for item in data["capabilities"]} == {
        "resume-generation",
        "diagnosis-report",
        "job-frontier-refresh",
    }


async def test_resume_and_report_require_auth(client: AsyncClient):
    resume = await client.post(
        API + "/resumes", json={}, headers={"Idempotency-Key": "skill-key-0001"}
    )
    assert resume.status_code == 401
    assert resume.json()["code"] == 20001
    report = await client.post(
        API + "/reports", json={}, headers={"Idempotency-Key": "skill-key-0002"}
    )
    assert report.status_code == 401


async def test_resume_delegates_to_existing_service(
    client: AsyncClient, user_factory, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(resume_service, "_render_files", _fake_render)
    monkeypatch.setattr(settings, "resume_free_window_days", 0)
    me = await user_factory(phone="13900000070")

    created = await client.post(
        API + "/resumes",
        json={"title": "技能简历"},
        headers={**me["headers"], "Idempotency-Key": "skill-resume-0001"},
    )
    assert created.status_code == 202, created.text
    data = created.json()["data"]
    assert data["status"] == "QUEUED"
    assert data["poll_url"] == f"{API}/resumes/{data['task_id']}"

    detail = await client.get(f"{API}/resumes/{data['task_id']}", headers=me["headers"])
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["task"]["status"] == "SUCCEEDED"


async def test_report_delegates_to_existing_service(
    client: AsyncClient, user_factory, market, monkeypatch
):
    monkeypatch.setattr(settings, "report_require_education", False)
    monkeypatch.setattr(settings, "report_require_project", False)
    me = await user_factory(phone="13900000071")

    created = await client.post(
        API + "/reports",
        json={"target_job_id": "job-001", "focus": ["SKILL_GAP"]},
        headers={**me["headers"], "Idempotency-Key": "skill-report-0001"},
    )
    assert created.status_code == 202, created.text
    data = created.json()["data"]
    assert data["status"] == "SUCCEEDED"
    assert data["poll_url"] == f"{API}/reports/{data['report_id']}"

    detail = await client.get(f"{API}/reports/{data['report_id']}", headers=me["headers"])
    assert detail.status_code == 200


async def test_frontier_refresh_is_admin_only(
    client: AsyncClient, user_factory, session_factory
):
    normal = await user_factory(phone="13900000072")
    denied = await client.post(API + "/job-frontier/refresh", json={}, headers=normal["headers"])
    assert denied.status_code == 403
    assert denied.json()["code"] == 20008

    admin = await user_factory(phone="13900000073")
    await _set_role(session_factory, admin["id"], UserRole.SUPER_ADMIN)
    missing = await client.post(
        API + "/job-frontier/refresh",
        json={"include_jobs": False, "include_tech_frontier": False},
        headers=admin["headers"],
    )
    assert missing.status_code == 422
    unknown = await client.post(
        API + "/job-frontier/refresh",
        json={"job_sources": ["not_a_source"]},
        headers=admin["headers"],
    )
    assert unknown.status_code == 422


async def test_frontier_refresh_reports_run_status(
    client: AsyncClient, user_factory, session_factory, monkeypatch
):
    def _fake_jobs(request):
        return {"date": "2026-01-01", "sources": ["tencent_campus"], "collect": {"results": {}}}

    async def _fake_import_jobs():
        return {"jobs_added": 1}

    def _fake_snapshot(request):
        return {"source": "github", "items": [{"repo_id": "1"}]}

    async def _fake_import_snapshot(snapshot, request):
        return {"inserted": 1, "updated": 0}

    monkeypatch.setattr(skill_service, "_run_job_pipeline", _fake_jobs)
    monkeypatch.setattr(skill_service, "_import_job_samples", _fake_import_jobs)
    monkeypatch.setattr(skill_service, "_fetch_tech_frontier", _fake_snapshot)
    monkeypatch.setattr(skill_service, "_import_tech_frontier", _fake_import_snapshot)

    admin = await user_factory(phone="13900000074")
    await _set_role(session_factory, admin["id"], UserRole.SUPER_ADMIN)

    created = await client.post(
        API + "/job-frontier/refresh",
        json={"job_sources": ["tencent_campus"], "tech_limit": 10},
        headers=admin["headers"],
    )
    assert created.status_code == 202, created.text
    data = created.json()["data"]
    assert data["status"] == "queued"

    run_id = data["run_id"]
    detail = await client.get(f"{API}/job-frontier/refresh/{run_id}", headers=admin["headers"])
    assert detail.status_code == 200, detail.text
    run = detail.json()["data"]["run"]
    assert run["status"] == "succeeded"
    assert run["steps"]["jobs"]["import"] == {"jobs_added": 1}
    assert run["steps"]["tech_frontier"] == {"inserted": 1, "updated": 0}

    missing = await client.get(f"{API}/job-frontier/refresh/not-exists", headers=admin["headers"])
    assert missing.status_code == 404
    assert missing.json()["code"] == 10002
