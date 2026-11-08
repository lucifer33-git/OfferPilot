"""简历生成排队：全局并发、并发上限、用户级去重、队列满与等待超时。

测试说明：
- 全局并发闸门是进程内 `asyncio.Semaphore`，单测通过 monkeypatch 调整配置；
- 编译函数用阻塞版假渲染器模拟真实 xelatex，验证「排队中 / 生成中」状态区分；
- 队列满与等待超时都必须是明确错误，不允许请求静默挂起。
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from datetime import timedelta
from pathlib import Path

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.models import ResumeTask, User
from app.services import resume as resume_service
from app.utils.context import utcnow
from tests.test_resumes_api import _fake_render

API = "/api/v1/resumes"


async def _insert_task(
    session_factory,
    *,
    user_id: str,
    status: str = "QUEUED",
    title: str = "我的简历",
    template: str = "classic",
    idempotency_key: str | None = None,
    created_at=None,
) -> str:
    task_id = str(uuid.uuid4())
    async with session_factory() as db:
        db.add(
            ResumeTask(
                id=task_id,
                user_id=user_id,
                status=status,
                title=title,
                template=template,
                idempotency_key=idempotency_key or f"key-{task_id}",
                **({"created_at": created_at} if created_at is not None else {}),
            )
        )
        await db.commit()
    return task_id


async def _insert_user(session_factory, *, phone: str) -> str:
    user_id = str(uuid.uuid4())
    async with session_factory() as db:
        db.add(
            User(
                id=user_id,
                phone=phone,
                password_hash="hash",
                nickname="queue-tester",
                entitlement_type="STANDARD",
                quota_remaining=10,
            )
        )
        await db.commit()
    return user_id


async def _task_status(session_factory, task_id: str) -> str:
    async with session_factory() as db:
        return (
            await db.scalar(select(ResumeTask.status).where(ResumeTask.id == task_id))
        ) or "MISSING"


async def test_same_user_single_active_task(
    client: AsyncClient, user_factory, session_factory, monkeypatch, tmp_path
):
    """同用户已有活动任务：同参复用，不同参 409 / 50007。"""
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "resume_free_window_days", 0)
    me = await user_factory(phone="13900000080")
    existing_id = await _insert_task(
        session_factory, user_id=me["id"], idempotency_key="existing-active-key"
    )

    different = await client.post(
        API,
        json={"title": "另一份简历", "template_id": "compact"},
        headers={**me["headers"], "Idempotency-Key": "another-key-0001"},
    )
    assert different.status_code == 409, different.text
    assert different.json()["code"] == 50007

    # 同参不同幂等键：复用原任务，不重复扣额度
    same = await client.post(
        API,
        json={"title": "我的简历", "template_id": "classic"},
        headers={**me["headers"], "Idempotency-Key": "another-key-0002"},
    )
    assert same.status_code == 202, same.text
    assert same.json()["data"]["task_id"] == existing_id
    assert same.json()["data"]["quota_remaining"] == 10


async def test_queue_full_returns_explicit_error(
    client: AsyncClient, user_factory, session_factory, monkeypatch
):
    """全局 QUEUED 达到上限时，创建请求返回 503 / 50006 与 Retry-After。"""
    monkeypatch.setattr(settings, "resume_queue_max_pending", 1)
    me = await user_factory(phone="13900000081")
    filler_user_id = await _insert_user(session_factory, phone="13900000082")
    await _insert_task(session_factory, user_id=filler_user_id, idempotency_key="filler-1")

    response = await client.post(
        API,
        json={"title": "我的简历"},
        headers={**me["headers"], "Idempotency-Key": "queue-full-key-0001"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["code"] == 50006
    assert response.headers.get("Retry-After") == "30"

    # 被拒绝的请求不落任务、不扣额度
    quota = await client.get("/api/v1/users/me/quota", headers=me["headers"])
    assert quota.json()["data"]["quota"]["quota_remaining"] == 10


async def test_queue_wait_timeout_marks_task_failed(
    client: AsyncClient, session_factory, monkeypatch
):
    """等待超过上限：任务标记 FAILED，error.code=RESUME_QUEUE_TIMEOUT。"""
    monkeypatch.setattr(settings, "resume_queue_max_wait_seconds", 1)
    user_id = await _insert_user(session_factory, phone="13900000083")
    task_id = await _insert_task(
        session_factory,
        user_id=user_id,
        created_at=utcnow() - timedelta(seconds=5),
    )

    await resume_service.run_task(task_id)

    async with session_factory() as db:
        task = await db.get(ResumeTask, task_id)
        assert task is not None
        assert task.status == "FAILED"
        assert task.error["code"] == "RESUME_QUEUE_TIMEOUT"
        assert task.error["retryable"] is True


async def test_queued_waits_while_compile_slot_busy(
    client: AsyncClient, session_factory, monkeypatch, tmp_path
):
    """并发上限 1 时：执行中的任务是 PROCESSING，等待中的任务保持 QUEUED。"""
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "resume_compile_max_concurrency", 1)
    monkeypatch.setattr(settings, "resume_queue_max_wait_seconds", 30)

    first_user = await _insert_user(session_factory, phone="13900000084")
    second_user = await _insert_user(session_factory, phone="13900000085")
    first_task = await _insert_task(session_factory, user_id=first_user)
    second_task = await _insert_task(session_factory, user_id=second_user)

    started = threading.Event()
    release = threading.Event()

    def _blocking_render(task_id: str, tex: str, photo_path: Path | None = None):
        started.set()
        assert release.wait(timeout=10), "阻塞渲染器未被释放"
        return _fake_render(task_id, tex, photo_path)

    monkeypatch.setattr(resume_service, "_render_files", _blocking_render)

    first_run = asyncio.create_task(resume_service.run_task(first_task))
    try:
        assert await asyncio.to_thread(started.wait, 5), "首个任务未开始编译"
        assert await _task_status(session_factory, first_task) == "PROCESSING"

        second_run = asyncio.create_task(resume_service.run_task(second_task))
        await asyncio.sleep(0.1)
        # 第二个任务拿不到并发槽位，必须仍是 QUEUED（前端显示「排队中」）
        assert await _task_status(session_factory, second_task) == "QUEUED"
    finally:
        release.set()

    await asyncio.gather(first_run, second_run)
    assert await _task_status(session_factory, first_task) == "SUCCEEDED"
    assert await _task_status(session_factory, second_task) == "SUCCEEDED"
