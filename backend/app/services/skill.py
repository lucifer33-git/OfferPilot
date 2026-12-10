"""技能 API 服务层：把三块既有能力聚合为稳定的调用入口。

约束（不另起一套）：
- 简历生成与诊断报告不重写业务，直接复用 `app.services.resume` / `app.services.report`；
- 抓取复用 `backend/scripts` 下已有的采集、标准化、聚合、入库脚本，不新增第二套抓取实现；
- 抓取运行状态保存在进程内（与简历任务相同的单进程部署前提），进程重启后旧记录不可查询。
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections import OrderedDict
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

from app.core.errors import ApiError
from app.db.session import SessionLocal
from app.schemas.skill import JobFrontierRefreshRequest

logger = logging.getLogger("app.skill")

# 运行记录保留时长与条数上限：抓取是低频运维动作，进程内字典足够
RUN_TTL_SECONDS = 6 * 3600
MAX_RUNS = 50

_runs: OrderedDict[str, dict[str, Any]] = OrderedDict()


def _now() -> datetime:
    return datetime.now(UTC)


def _prune_runs() -> None:
    cutoff = _now() - timedelta(seconds=RUN_TTL_SECONDS)
    for run_id, run in list(_runs.items()):
        if run["status"] in {"succeeded", "failed"} and run["updated_at"] < cutoff:
            _runs.pop(run_id, None)
    while len(_runs) > MAX_RUNS:
        _runs.popitem(last=False)


def create_run(request: JobFrontierRefreshRequest) -> dict[str, Any]:
    """登记一次抓取运行，返回可变记录（由 `run_job_frontier` 更新）。"""
    _prune_runs()
    run = {
        "run_id": uuid4().hex,
        "kind": "job-frontier",
        "status": "queued",
        "request": request.model_dump(),
        "steps": {},
        "error": None,
        "created_at": _now(),
        "updated_at": _now(),
    }
    _runs[run["run_id"]] = run
    return run


def get_run(run_id: str) -> dict[str, Any]:
    run = _runs.get(run_id)
    if run is None:
        raise ApiError(10002, "抓取任务不存在或已过期")
    return run


def serialize_run(run: dict[str, Any]) -> dict[str, Any]:
    """只输出可 JSON 序列化的字段，不暴露内部对象。"""
    return {
        "run_id": run["run_id"],
        "kind": run["kind"],
        "status": run["status"],
        "request": run["request"],
        "steps": run["steps"],
        "error": run["error"],
        "created_at": run["created_at"].isoformat(timespec="seconds"),
        "updated_at": run["updated_at"].isoformat(timespec="seconds"),
    }


def _run_job_pipeline(request: JobFrontierRefreshRequest) -> dict[str, Any]:
    """采集 → 标准化 → 聚合 → 本地 SQLite，全部为既有脚本函数。"""
    from scripts.job_market.aggregate import aggregate_all
    from scripts.job_market.collect import collect_all
    from scripts.job_market.common import today_str
    from scripts.job_market.load_sqlite import load_all
    from scripts.job_market.normalize import normalize_all
    from scripts.job_market.sources import SOURCES

    date_str = today_str()
    sources = list(request.job_sources or SOURCES)
    outcome = collect_all(date_str, sources, request.details_limit)
    if outcome["errors"] and not outcome["results"]:
        raise RuntimeError(f"全部岗位来源采集失败：{outcome['errors']}")
    return {
        "date": date_str,
        "sources": sources,
        "collect": outcome,
        "normalize": normalize_all(),
        "aggregate": aggregate_all(),
        "load": load_all(),
    }


async def _import_job_samples() -> dict[str, Any]:
    """把标准化 CSV 导入应用数据库（复用运维脚本的幂等导入）。"""
    from scripts.import_jobs_samples import DEFAULT_FILE, import_rows, load_rows

    if not DEFAULT_FILE.is_file():
        return {"skipped": "标准化样本不存在，跳过入库"}
    rows = load_rows(DEFAULT_FILE)
    async with SessionLocal() as session:
        return await import_rows(session, rows)


def _fetch_tech_frontier(request: JobFrontierRefreshRequest) -> dict[str, Any]:
    """调用 GitHub 公开 Search API 并组装快照（与脚本刷新共用 `build_snapshot`）。"""
    from scripts.refresh_tech_frontier import build_snapshot
    from scripts.tech_frontier.github import GitHubSearchClient

    since = date.today() - timedelta(days=request.window_days)
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    with GitHubSearchClient(since=since, min_stars=request.min_stars, token=token) as client:
        rows, meta = client.fetch(limit=request.tech_limit, max_pages=request.max_pages)
    if not rows:
        raise RuntimeError("GitHub 返回 0 条符合条件的仓库，未写入快照")
    return build_snapshot(
        rows,
        meta,
        since=since,
        window_days=request.window_days,
    )


async def _import_tech_frontier(
    snapshot: dict[str, Any], request: JobFrontierRefreshRequest
) -> dict[str, Any]:
    from scripts.tech_frontier.importer import import_document

    async with SessionLocal() as session:
        return await import_document(
            session,
            snapshot,
            limit=request.tech_limit,
            window_days=request.window_days,
        )


async def run_job_frontier(run_id: str) -> None:
    """后台执行抓取，逐步写入运行记录；单步失败不中断另一条链路。"""
    run = _runs.get(run_id)
    if run is None:
        return
    request = JobFrontierRefreshRequest(**run["request"])
    run["status"] = "running"
    run["updated_at"] = _now()
    failures: list[str] = []

    if request.include_jobs:
        try:
            summary = await asyncio.to_thread(_run_job_pipeline, request)
            summary["import"] = await _import_job_samples()
            run["steps"]["jobs"] = summary
        except Exception as exc:  # noqa: BLE001 采集失败要落到运行记录，供调用方排障
            logger.warning("岗位抓取失败 run_id=%s", run_id, exc_info=True)
            run["steps"]["jobs"] = {"status": "failed", "error": str(exc)[:300]}
            failures.append("jobs")

    if request.include_tech_frontier:
        try:
            snapshot = await asyncio.to_thread(_fetch_tech_frontier, request)
            run["steps"]["tech_frontier"] = await _import_tech_frontier(snapshot, request)
        except Exception as exc:  # noqa: BLE001
            logger.warning("技术前沿抓取失败 run_id=%s", run_id, exc_info=True)
            run["steps"]["tech_frontier"] = {"status": "failed", "error": str(exc)[:300]}
            failures.append("tech_frontier")

    run["status"] = "failed" if failures else "succeeded"
    run["error"] = f"以下步骤失败：{', '.join(failures)}" if failures else None
    run["updated_at"] = _now()


__all__ = [
    "create_run",
    "get_run",
    "run_job_frontier",
    "serialize_run",
]
