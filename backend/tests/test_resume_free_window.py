"""新用户 14 天简历免费窗口：口径、额度展示与扣减行为。

覆盖：
- 窗口内不扣额度，且接口返回 `quota_mode=FREE_WINDOW` / `resume_free`；
- 第 14 天边界按注册时刻精确到秒，超出后回到原有扣减逻辑；
- 窗口可通过配置关闭（`RESUME_FREE_WINDOW_DAYS=0`）。
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from httpx import AsyncClient

from app.core.config import settings
from app.models import User
from app.services import quota as quota_service
from app.services import resume as resume_service
from app.utils.context import utcnow

API = "/api/v1/resumes"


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


def _user_with_age(*, days: int, seconds: int = 0) -> User:
    return User(
        phone="13900000099",
        password_hash="hash",
        nickname="tester",
        entitlement_type="STANDARD",
        quota_remaining=10,
        created_at=utcnow() - timedelta(days=days, seconds=seconds),
    )


def test_free_window_active_on_day_14(monkeypatch):
    monkeypatch.setattr(settings, "resume_free_window_days", 14)
    # 第 14 天尚未走完：仍属免费窗口（含第 14 天）
    user = _user_with_age(days=13, seconds=3600)

    assert quota_service.is_resume_free_active(user) is True
    assert quota_service.quota_mode(user) == quota_service.QUOTA_MODE_FREE_WINDOW
    payload = quota_service.resume_free_payload(user)
    assert payload["active"] is True
    assert payload["window_days"] == 14
    assert payload["ends_at"] is not None


def test_free_window_expires_after_registration_day_14(monkeypatch):
    monkeypatch.setattr(settings, "resume_free_window_days", 14)
    user = _user_with_age(days=14, seconds=1)

    assert quota_service.is_resume_free_active(user) is False
    assert quota_service.quota_mode(user) == quota_service.QUOTA_MODE_QUOTA
    assert quota_service.resume_free_payload(user) == {
        "active": False,
        "ends_at": None,
        "window_days": 14,
    }


def test_free_window_can_be_disabled(monkeypatch):
    monkeypatch.setattr(settings, "resume_free_window_days", 0)
    user = _user_with_age(days=0)

    assert quota_service.resume_free_ends_at(user) is None
    assert quota_service.is_resume_free_active(user) is False


async def test_free_window_resume_does_not_consume_quota(
    client: AsyncClient, user_factory, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(resume_service, "_render_files", _fake_render)
    monkeypatch.setattr(settings, "resume_free_window_days", 14)
    me = await user_factory(phone="13900000070")

    # 注册响应本身就要带免费窗口口径，前端登录后即可正确展示
    assert me["user"]["resume_quota_mode"] == "FREE_WINDOW"
    assert me["user"]["resume_free"]["active"] is True
    assert me["user"]["quota_remaining"] == 10

    created = await client.post(
        API,
        json={"title": "我的简历"},
        headers={**me["headers"], "Idempotency-Key": "free-window-key-0001"},
    )
    assert created.status_code == 202, created.text
    data = created.json()["data"]
    assert data["quota_remaining"] == 10
    assert data["resume_quota_mode"] == "FREE_WINDOW"
    assert data["resume_free"]["active"] is True

    quota = await client.get("/api/v1/users/me/quota", headers=me["headers"])
    assert quota.status_code == 200
    quota_data = quota.json()["data"]["quota"]
    assert quota_data["resume_quota_mode"] == "FREE_WINDOW"
    assert quota_data["quota_remaining"] == 10

    profile = await client.get("/api/v1/users/me", headers=me["headers"])
    user_payload = profile.json()["data"]["user"]
    assert user_payload["resume_quota_mode"] == "FREE_WINDOW"
    assert user_payload["quota_remaining"] == 10
