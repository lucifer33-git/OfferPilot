"""学习资源接口：公开查询、推荐、管理员权限/CRUD/审计、URL 导入。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.learning.fetch import FetchResult
from app.models import (
    JobSkillProfile,
    LearningResource,
    LearningResourceAudit,
    StudyPlan,
    StudyPlanTask,
    User,
    UserRole,
)
from app.services import learning as learning_service
from tests.helpers import register_user

API = "/api/v1"


async def _seed_resource(
    session_factory,
    slug: str,
    *,
    status: str = "PUBLISHED",
    category: str = "COMPUTER",
    tags: list[str] | None = None,
    audience: list[str] | None = None,
    sort_weight: int = 0,
    title: str | None = None,
) -> None:
    async with session_factory() as session:
        session.add(
            LearningResource(
                slug=slug,
                title=title or f"资源 {slug}",
                category=category,
                summary="摘要",
                tags=tags or [],
                audience=audience or [],
                difficulty="BEGINNER",
                estimated_minutes=30,
                body_markdown=f"# {slug}\n\n正文",
                status=status,
                sort_weight=sort_weight,
                source_type="SEED",
            )
        )
        await session.commit()


async def _make_admin(client, session_factory, phone: str) -> dict:
    identity = await register_user(client, phone=phone, nickname="管理员")
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == identity["id"]))
        user.role = UserRole.SUPER_ADMIN
        await session.commit()
    return identity


@pytest.mark.asyncio
async def test_public_list_filters_and_pagination(client, session_factory):
    await _seed_resource(session_factory, "py", tags=["Python"], audience=["实习"], sort_weight=10)
    await _seed_resource(
        session_factory,
        "sql",
        tags=["SQL"],
        audience=["应届"],
        category="FINANCE_ACCOUNTING",
        sort_weight=5,
    )
    await _seed_resource(session_factory, "draft", status="DRAFT", tags=["Python"])

    response = await client.get(f"{API}/learning/resources")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["total"] == 2
    assert [item["id"] for item in data["items"]] == ["py", "sql"]
    assert all(item["status"] == "PUBLISHED" for item in data["items"])
    assert "body_markdown" not in data["items"][0]

    response = await client.get(
        f"{API}/learning/resources", params={"category": "FINANCE_ACCOUNTING"}
    )
    assert [item["id"] for item in response.json()["data"]["items"]] == ["sql"]

    response = await client.get(f"{API}/learning/resources", params={"tag": "Python"})
    assert [item["id"] for item in response.json()["data"]["items"]] == ["py"]

    response = await client.get(f"{API}/learning/resources", params={"q": "摘要"})
    assert response.json()["data"]["total"] == 2

    response = await client.get(f"{API}/learning/resources", params={"category": "OTHER"})
    assert response.status_code == 422
    assert response.json()["code"] == 70012


@pytest.mark.asyncio
async def test_detail_returns_markdown_and_hides_unpublished(client, session_factory):
    await _seed_resource(session_factory, "py")
    await _seed_resource(session_factory, "draft", status="DRAFT")
    await _seed_resource(session_factory, "old", status="ARCHIVED")

    response = await client.get(f"{API}/learning/resources/py")
    assert response.status_code == 200
    assert response.json()["data"]["body_markdown"].startswith("# py")

    for slug in ("draft", "old", "missing"):
        response = await client.get(f"{API}/learning/resources/{slug}")
        assert response.status_code == 404
        assert response.json()["code"] == 70011


@pytest.mark.asyncio
async def test_recommendations_match_plan_skills(client, session_factory):
    identity = await register_user(client, phone="13900000021")
    await _seed_resource(session_factory, "py", tags=["Python"], sort_weight=1)
    await _seed_resource(session_factory, "java", tags=["Java"])

    async with session_factory() as session:
        plan = StudyPlan(
            user_id=identity["id"],
            title="测试计划",
            target_job_title="后端",
            status="ACTIVE",
            gap_summary={"skills": [{"skill_name": "Python", "skill_code": "SK001"}]},
        )
        session.add(plan)
        await session.flush()
        session.add(
            StudyPlanTask(
                plan_id=plan.id,
                week_index=1,
                sort_order=1,
                title="补齐 Python",
                skill_name="Python",
                skill_code="SK001",
            )
        )
        await session.commit()

    response = await client.get(
        f"{API}/learning/recommendations", headers=identity["headers"]
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["plan"]["title"] == "测试计划"
    assert [item["resource"]["id"] for item in data["items"]] == ["py"]
    assert "Python" in data["items"][0]["matched_skills"]


@pytest.mark.asyncio
async def test_recommendations_without_plan_is_empty_not_error(client):
    identity = await register_user(client, phone="13900000022")
    response = await client.get(
        f"{API}/learning/recommendations", headers=identity["headers"]
    )
    assert response.status_code == 200
    assert response.json()["data"]["reason"] == "NO_ACTIVE_PLAN"
    assert response.json()["data"]["items"] == []


@pytest.mark.asyncio
async def test_admin_endpoints_require_admin_role(client, session_factory):
    identity = await register_user(client, phone="13900000023")
    response = await client.get(f"{API}/learning/admin/resources", headers=identity["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 20008

    response = await client.post(
        f"{API}/learning/admin/resources",
        headers=identity["headers"],
        json={
            "title": "x",
            "category": "COMPUTER",
            "body_markdown": "# x",
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_crud_publish_archive_and_audit(client, session_factory):
    admin = await _make_admin(client, session_factory, "13900000024")
    headers = admin["headers"]

    created = await client.post(
        f"{API}/learning/admin/resources",
        headers=headers,
        json={
            "slug": "custom-demo",
            "title": "后台新增",
            "category": "COMPUTER",
            "tags": ["Python"],
            "body_markdown": "# 正文",
            "status": "DRAFT",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["data"]["status"] == "DRAFT"

    # 草稿不可见，但管理员可按 id 取到完整正文
    assert (await client.get(f"{API}/learning/resources/custom-demo")).status_code == 404
    admin_detail = await client.get(
        f"{API}/learning/admin/resources/custom-demo", headers=headers
    )
    assert admin_detail.status_code == 200
    assert admin_detail.json()["data"]["body_markdown"] == "# 正文"
    assert (
        await client.get(f"{API}/learning/admin/resources/custom-demo")
    ).status_code == 401

    published = await client.patch(
        f"{API}/learning/admin/resources/custom-demo",
        headers=headers,
        json={"status": "PUBLISHED", "sort_weight": 99},
    )
    assert published.status_code == 200
    assert published.json()["data"]["status"] == "PUBLISHED"

    visible = await client.get(f"{API}/learning/resources/custom-demo")
    assert visible.status_code == 200

    admin_list = await client.get(
        f"{API}/learning/admin/resources", headers=headers, params={"status": "PUBLISHED"}
    )
    assert [item["id"] for item in admin_list.json()["data"]["items"]] == ["custom-demo"]

    archived = await client.patch(
        f"{API}/learning/admin/resources/custom-demo",
        headers=headers,
        json={"status": "ARCHIVED"},
    )
    assert archived.json()["data"]["status"] == "ARCHIVED"
    assert (await client.get(f"{API}/learning/resources/custom-demo")).status_code == 404
    assert (
        await client.get(f"{API}/learning/resources")
    ).json()["data"]["total"] == 0

    audits = await client.get(
        f"{API}/learning/admin/resources/custom-demo/audits", headers=headers
    )
    assert audits.status_code == 200
    actions = [item["action"] for item in audits.json()["data"]["items"]]
    assert actions == ["ARCHIVE", "PUBLISH", "CREATE"]
    assert audits.json()["data"]["items"][0]["actor_id"] == admin["id"]


@pytest.mark.asyncio
async def test_admin_bulk_import_reads_front_matter(client, session_factory):
    admin = await _make_admin(client, session_factory, "13900000025")
    markdown = """---
id: imported-demo
title: 导入资源
category: FINANCE_ACCOUNTING
tags: [会计]
status: PUBLISHED
---

# 导入正文
"""
    response = await client.post(
        f"{API}/learning/admin/resources/import",
        headers=admin["headers"],
        files={"files": ("demo.md", markdown.encode("utf-8"), "text/markdown")},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["inserted"] == 1
    assert data["failures"] == []

    detail = await client.get(f"{API}/learning/resources/imported-demo")
    assert detail.status_code == 200
    assert detail.json()["data"]["category"] == "FINANCE_ACCOUNTING"


@pytest.mark.asyncio
async def test_admin_import_rejects_unknown_category(client, session_factory):
    admin = await _make_admin(client, session_factory, "13900000026")
    markdown = """---
id: bad-category
title: 非法分类
category: OTHER
---

正文
"""
    response = await client.post(
        f"{API}/learning/admin/resources/import",
        headers=admin["headers"],
        files={"files": ("bad.md", markdown.encode("utf-8"), "text/markdown")},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["inserted"] == 0
    assert data["failures"][0]["file"] == "bad.md"
    assert "分类非法" in data["failures"][0]["reason"]


@pytest.mark.asyncio
async def test_reference_import_saves_clean_draft(client, session_factory, monkeypatch):
    admin = await _make_admin(client, session_factory, "13900000027")
    html_markdown = "# 参考标题\n\n清洗后的正文"
    fetched_at = datetime(2026, 11, 6, tzinfo=UTC)

    def fake_fetch(url: str) -> FetchResult:
        return FetchResult(
            url=url,
            title="参考标题",
            markdown=html_markdown,
            content_type="text/html",
            fetched_at=fetched_at,
        )

    monkeypatch.setattr(learning_service, "fetch_reference", fake_fetch)
    response = await client.post(
        f"{API}/learning/references",
        headers=admin["headers"],
        json={"url": "https://example.com/article"},
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["status"] == "DRAFT"
    assert data["source_type"] == "URL_IMPORT"
    assert data["source_url"] == "https://example.com/article"
    assert data["original_title"] == "参考标题"
    assert data["body_markdown"] == html_markdown
    assert data["preview_markdown"] == html_markdown
    assert "<script" not in data["preview_markdown"]

    # 草稿不进公开列表
    assert (
        await client.get(f"{API}/learning/resources")
    ).json()["data"]["total"] == 0

    async with session_factory() as session:
        audits = (
            await session.scalars(
                select(LearningResourceAudit).where(
                    LearningResourceAudit.action == "URL_IMPORT"
                )
            )
        ).all()
    assert len(audits) == 1


@pytest.mark.asyncio
async def test_reference_import_requires_admin(client):
    identity = await register_user(client, phone="13900000028")
    response = await client.post(
        f"{API}/learning/references",
        headers=identity["headers"],
        json={"url": "https://example.com/a"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == 20008


@pytest.mark.asyncio
async def test_reference_import_requires_login(client):
    response = await client.post(
        f"{API}/learning/references", json={"url": "https://example.com/a"}
    )
    assert response.status_code == 401
    assert response.json()["code"] == 20001


@pytest.mark.asyncio
async def test_resource_request_dedupes_within_24h(client, session_factory):
    async with session_factory() as session:
        session.add(
            JobSkillProfile(
                role_key="frontend",
                role_name="前端开发",
                category="COMPUTER",
                aliases=["前端开发工程师"],
                skills=["Vue"],
                fallback_tags=[],
                status="ACTIVE",
                sort_weight=100,
            )
        )
        await session.commit()

    identity = await register_user(client, phone="13900000029")
    headers = identity["headers"]
    payload = {"targetJobTitle": "前端开发工程师", "description": "想学 Vue3"}

    first = await client.post(
        f"{API}/learning/resource-requests", headers=headers, json=payload
    )
    assert first.status_code == 201, first.text
    data = first.json()["data"]
    assert data["created"] is True
    assert data["role_key"] == "frontend"
    assert data["status"] == "PENDING"
    assert data["note"] == "想学 Vue3"

    second = await client.post(
        f"{API}/learning/resource-requests", headers=headers, json=payload
    )
    assert second.status_code == 200
    duplicate = second.json()["data"]
    assert duplicate["created"] is False
    assert duplicate["id"] == data["id"]


@pytest.mark.asyncio
async def test_resource_request_admin_list_aggregated_by_job(client, session_factory):
    first = await register_user(client, phone="13900000030")
    second = await register_user(client, phone="13900000031")
    for identity in (first, second):
        response = await client.post(
            f"{API}/learning/resource-requests",
            headers=identity["headers"],
            json={"target_job_title": "算法工程师"},
        )
        assert response.status_code == 201

    non_admin = await client.get(
        f"{API}/learning/admin/resource-requests", headers=first["headers"]
    )
    assert non_admin.status_code == 403
    assert non_admin.json()["code"] == 20008

    admin = await _make_admin(client, session_factory, "13900000032")
    response = await client.get(
        f"{API}/learning/admin/resource-requests", headers=admin["headers"]
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["target_job_title"] == "算法工程师"
    assert data["items"][0]["count"] == 2
    assert data["items"][0]["pending_count"] == 2
