"""简历任务启动兜底：残留的 QUEUED/PROCESSING 应被标记为可重试失败。"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.db import session as db_session
from app.models import ResumeTask, User
from app.services.resume import recover_interrupted_tasks


async def test_recover_marks_interrupted_tasks_failed(session_factory, monkeypatch):
    monkeypatch.setattr(db_session, "SessionLocal", session_factory)

    user_id = str(uuid.uuid4())
    async with session_factory() as db:
        db.add(
            User(
                id=user_id,
                phone="13800000000",
                password_hash="hash",
                nickname="tester",
            )
        )
        for index, status in enumerate(("QUEUED", "PROCESSING", "SUCCEEDED")):
            db.add(
                ResumeTask(
                    id=f"task-{index}",
                    user_id=user_id,
                    status=status,
                    idempotency_key=f"key-{index}",
                )
            )
        await db.commit()

    recovered = await recover_interrupted_tasks()
    assert recovered == 2

    async with session_factory() as db:
        tasks = {
            task.id: task for task in (await db.scalars(select(ResumeTask))).all()
        }

    for task_id in ("task-0", "task-1"):
        task = tasks[task_id]
        assert task.status == "FAILED"
        assert task.error == {
            "code": "RESUME_TASK_INTERRUPTED",
            "message": "服务重启导致任务中断，请重新提交",
            "retryable": True,
        }
        assert task.completed_at is not None

    succeeded = tasks["task-2"]
    assert succeeded.status == "SUCCEEDED"
    assert succeeded.error is None
    assert succeeded.completed_at is None
