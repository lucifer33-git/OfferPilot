"""技术前沿离线导入测试：固定快照幂等、limit、字段更新与聚合口径。"""

from __future__ import annotations

import copy
from datetime import datetime

from sqlalchemy import func, select

from app.models import TechFrontierRepo
from scripts.tech_frontier.common import (
    DEFAULT_STUB_FILE,
    aggregate_rows,
    load_json_file,
    normalize_document,
)
from scripts.tech_frontier.importer import import_document


def _snapshot() -> dict:
    return load_json_file(DEFAULT_STUB_FILE)


async def test_import_is_idempotent_by_repo_id(session_factory):
    document = _snapshot()
    async with session_factory() as session:
        first = await import_document(session, document, limit=10)
    async with session_factory() as session:
        second = await import_document(session, document, limit=10)
        count = await session.scalar(
            select(func.count()).select_from(TechFrontierRepo)
        )

    assert first["inserted"] == 10
    assert first["updated"] == 0
    assert second["inserted"] == 0
    assert second["updated"] == 10
    assert count == 10
    assert second["total_in_db"] == 10


async def test_limit_caps_imported_rows(session_factory):
    document = _snapshot()
    async with session_factory() as session:
        summary = await import_document(session, document, limit=3)
        count = await session.scalar(
            select(func.count()).select_from(TechFrontierRepo)
        )

    assert summary["items_used"] == 3
    assert summary["truncated"] is True
    assert summary["inserted"] == 3
    assert count == 3


async def test_changed_fields_are_updated_not_duplicated(session_factory):
    document = _snapshot()
    first_item = copy.deepcopy(document["items"][0])
    async with session_factory() as session:
        await import_document(
            session, {"source": document["source"], "fetched_at": document["fetched_at"],
                      "items": [first_item]}, limit=1
        )

    changed = copy.deepcopy(first_item)
    changed["stars"] = int(first_item["stars"]) + 1
    changed["description"] = "updated description"
    async with session_factory() as session:
        summary = await import_document(
            session, {"source": document["source"], "fetched_at": document["fetched_at"],
                      "items": [changed]}, limit=1
        )
        row = await session.scalar(
            select(TechFrontierRepo).where(TechFrontierRepo.repo_id == changed["repo_id"])
        )
        count = await session.scalar(
            select(func.count()).select_from(TechFrontierRepo)
        )

    assert summary["inserted"] == 0
    assert summary["updated"] == 1
    assert count == 1
    assert row is not None
    assert row.stars == changed["stars"]
    assert row.description == "updated description"


def test_aggregate_rows_counts_languages_topics_and_new_repos():
    reference = datetime(2026, 11, 6, 5, 0, 0)
    rows = [
        {
            "primary_language": "Python",
            "topics": ["ai", "python"],
            "repo_created_at": datetime(2026, 10, 20, 0, 0, 0),
        },
        {
            "primary_language": "Python",
            "topics": ["ai", "web"],
            "repo_created_at": datetime(2025, 1, 1, 0, 0, 0),
        },
        {
            "primary_language": None,
            "topics": ["web"],
            "repo_created_at": datetime(2026, 10, 25, 0, 0, 0),
        },
    ]

    aggregates = aggregate_rows(
        rows, reference_time=reference, window_days=30, top_n=2
    )

    assert aggregates["languages"] == [
        {"name": "Python", "repo_count": 2},
        {"name": "未标注", "repo_count": 1},
    ]
    assert aggregates["topics"] == [
        {"name": "ai", "repo_count": 2},
        {"name": "web", "repo_count": 2},
    ]
    assert aggregates["new_repos_30d"] == 2


def test_normalize_document_skips_invalid_and_dedupes_repo_id():
    document = {
        "source": "stub",
        "fetched_at": "2026-11-06T13:00:00+08:00",
        "items": [
            {"repo_id": 1, "full_name": "acme/one", "stars": 10},
            {"repo_id": 0, "full_name": "acme/zero"},
            {"full_name": "acme/no-id"},
            {"repo_id": 1, "full_name": "acme/one-renamed", "stars": 20},
        ],
    }

    rows, collected_at, source, raw_total = normalize_document(document, limit=10)

    assert raw_total == 4
    assert source == "stub"
    assert len(rows) == 1
    assert rows[0]["repo_id"] == 1
    assert rows[0]["full_name"] == "acme/one-renamed"
    assert rows[0]["stars"] == 20
    assert collected_at == datetime(2026, 11, 6, 5, 0, 0)
