"""技术前沿看板只读接口：聚合口径、分页、空态与参数上限。"""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from httpx import AsyncClient

from app.models import TechFrontierRepo

API = "/api/v1/dashboard/tech-frontier"


def _row(
    repo_id: int,
    full_name: str,
    *,
    language: str | None,
    stars: int,
    topics: list[str],
    created_at: datetime,
    description: str | None,
) -> TechFrontierRepo:
    return TechFrontierRepo(
        id=str(uuid4()),
        repo_id=repo_id,
        full_name=full_name,
        name=full_name.split("/")[-1],
        owner=full_name.split("/")[0],
        primary_language=language,
        stars=stars,
        topics=topics,
        description=description,
        repo_created_at=created_at,
        pushed_at=datetime(2026, 11, 1, 12, 0, 0),
        collected_at=datetime(2026, 11, 6, 5, 0, 0),
        source="github_snapshot",
    )


async def _seed(session_factory):
    async with session_factory() as session:
        session.add_all(
            [
                _row(
                    1,
                    "alpha/one",
                    language="Python",
                    stars=900,
                    topics=["ai", "python"],
                    created_at=datetime(2026, 10, 20, 0, 0, 0),
                    description="Alpha tooling",
                ),
                _row(
                    2,
                    "beta/two",
                    language="Python",
                    stars=500,
                    topics=["ai", "web"],
                    created_at=datetime(2025, 1, 1, 0, 0, 0),
                    description="Beta UI",
                ),
                _row(
                    3,
                    "gamma/three",
                    language="TypeScript",
                    stars=100,
                    topics=["web"],
                    created_at=datetime(2026, 10, 25, 0, 0, 0),
                    description=None,
                ),
                _row(
                    4,
                    "delta/four",
                    language=None,
                    stars=50,
                    topics=[],
                    created_at=datetime(2025, 3, 1, 0, 0, 0),
                    description="No language",
                ),
            ]
        )
        await session.commit()


async def test_tech_frontier_aggregates_and_items(client: AsyncClient, session_factory):
    await _seed(session_factory)
    response = await client.get(
        API, params={"page": 1, "page_size": 2, "top_n": 2}
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["refreshed_at"] == "2026-11-06T13:00:00+08:00"
    assert data["window_days"] == 30
    assert data["new_repos_since"] == "2026-10-07"
    assert data["source"] == "github_snapshot"
    assert "固定快照" in data["source_note"]
    assert data["sample_size"] == 4
    assert data["top_n"] == 2

    assert data["aggregates"]["languages"] == [
        {"name": "Python", "repo_count": 2, "ratio": 0.5},
        {"name": "未标注", "repo_count": 1, "ratio": 0.25},
    ]
    assert data["aggregates"]["topics"] == [
        {"name": "ai", "repo_count": 2, "ratio": 0.5},
        {"name": "web", "repo_count": 2, "ratio": 0.5},
    ]
    assert data["aggregates"]["new_repos_30d"] == 2

    assert len(data["items"]) == 2
    assert [item["repo_name"] for item in data["items"]] == [
        "alpha/one",
        "beta/two",
    ]
    # 条目只含四项，不返回 URL / topics / pushed_at，也不引导投递
    assert set(data["items"][0]) == {"repo_name", "language", "stars", "description"}
    assert data["items"][0]["description"] == "Alpha tooling"
    assert data["items"][1]["stars"] == 500

    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["total"] == 4
    assert data["has_next"] is True


async def test_tech_frontier_second_page(client: AsyncClient, session_factory):
    await _seed(session_factory)
    response = await client.get(API, params={"page": 2, "page_size": 2})
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert [item["repo_name"] for item in data["items"]] == [
        "gamma/three",
        "delta/four",
    ]
    assert data["items"][0]["description"] is None
    assert data["items"][1]["language"] is None
    assert data["has_next"] is False


async def test_tech_frontier_empty_state_is_honest(client: AsyncClient):
    response = await client.get(API)
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["refreshed_at"] is None
    assert data["source"] == "none"
    assert "尚未导入" in data["source_note"]
    assert data["sample_size"] == 0
    assert data["aggregates"] == {
        "languages": [],
        "topics": [],
        "new_repos_30d": 0,
    }
    assert data["items"] == []
    assert data["total"] == 0
    assert data["has_next"] is False


async def test_tech_frontier_rejects_invalid_pagination(client: AsyncClient):
    for params in (
        {"page": 0},
        {"page_size": 0},
        {"page_size": 51},
        {"top_n": 31},
    ):
        response = await client.get(API, params=params)
        assert response.status_code == 422, response.text
