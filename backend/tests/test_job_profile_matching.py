"""岗位-技能映射、标签归一、资源回退与缺口反馈。"""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import select

from app.learning.taxonomy import normalize_tag
from app.models import JobSkillProfile, LearningDemandFeedback, LearningResource, User, UserRole
from app.services.job_profiles import resolve_profile

API = "/api/v1"


def _profile(role_key: str, role_name: str, aliases: list[str], weight: int):
    return SimpleNamespace(
        role_key=role_key,
        role_name=role_name,
        aliases=aliases,
        skills=[],
        fallback_tags=[],
        category="COMPUTER",
        sort_weight=weight,
    )


def test_alias_normalization():
    assert normalize_tag("Vue3") == "Vue"
    assert normalize_tag("vue.js") == "Vue"
    assert normalize_tag("JS") == "JavaScript"
    assert normalize_tag("react.js") == "React"
    assert normalize_tag("Golang") == "Go"
    assert normalize_tag("K8s") == "Kubernetes"
    assert normalize_tag("数据分析") == "数据分析"


def test_resolve_profile_by_alias():
    frontend = _profile(
        "frontend", "前端开发", ["前端开发工程师", "web前端"], 100
    )
    backend = _profile("backend", "后端开发", ["后端开发工程师"], 90)
    assert (
        resolve_profile([backend, frontend], ["前端开发工程师"]).role_key
        == "frontend"
    )
    assert resolve_profile([backend, frontend], ["后端开发"]).role_key == "backend"
    assert resolve_profile([backend, frontend], ["产品经理"]) is None


async def _seed_profile(session_factory, **values) -> None:
    async with session_factory() as session:
        session.add(
            JobSkillProfile(
                role_key=values["role_key"],
                role_name=values["role_name"],
                category=values.get("category", "COMPUTER"),
                aliases=values.get("aliases", []),
                skills=values.get("skills", []),
                fallback_tags=values.get("fallback_tags", []),
                status="ACTIVE",
                sort_weight=values.get("sort_weight", 100),
            )
        )
        await session.commit()


async def _seed_resource(
    session_factory,
    slug: str,
    *,
    tags: list[str],
    title: str,
    category: str = "COMPUTER",
) -> None:
    async with session_factory() as session:
        session.add(
            LearningResource(
                slug=slug,
                title=title,
                category=category,
                summary="摘要",
                tags=tags,
                audience=[],
                difficulty="BEGINNER",
                estimated_minutes=30,
                body_markdown=f"# {title}\n\n正文",
                status="PUBLISHED",
                sort_weight=50,
                source_type="SEED",
            )
        )
        await session.commit()


async def test_frontend_plan_and_recommendations(client, session_factory, market, user_factory):
    await _seed_profile(
        session_factory,
        role_key="frontend",
        role_name="前端开发",
        aliases=["前端开发工程师", "前端"],
        skills=["JavaScript", "Vue", "React"],
        fallback_tags=["数据结构", "计算机网络"],
    )
    await _seed_resource(
        session_factory, "vue-guide", tags=["Vue3"], title="Vue 3 入门与工程实践"
    )

    me = await user_factory(phone="13900000030")
    response = await client.post(
        API + "/study-plans",
        json={"target_job_title": "前端开发工程师"},
        headers=me["headers"],
    )
    assert response.status_code == 202, response.text
    plan_id = response.json()["data"]["plan"]["id"]
    detail = await client.get(API + f"/study-plans/{plan_id}", headers=me["headers"])
    plan = detail.json()["data"]["plan"]
    assert plan["gap_summary"]["role_key"] == "frontend"
    assert plan["gap_summary"]["direction_status"] == "MATCHED"
    assert any(task["skill_name"] == "Vue" for task in plan["tasks"])

    recommend = await client.get(
        API + "/learning/recommendations", headers=me["headers"]
    )
    assert recommend.status_code == 200, recommend.text
    data = recommend.json()["data"]
    assert data["reason"] == "MATCHED"
    assert any(item["resource"]["slug"] == "vue-guide" for item in data["items"])


async def test_unknown_skill_falls_back_with_pending_status(client, session_factory, user_factory):
    await _seed_profile(
        session_factory,
        role_key="algorithm",
        role_name="算法",
        aliases=["算法工程师"],
        skills=["机器学习", "深度学习"],
        fallback_tags=["数据结构", "算法"],
    )
    await _seed_resource(
        session_factory,
        "cs-fundamentals",
        tags=["数据结构", "计算机网络", "数据库"],
        title="计算机基础：数据结构、网络与数据库",
    )

    me = await user_factory(phone="13900000031")
    response = await client.post(
        API + "/study-plans",
        json={"target_job_title": "算法工程师"},
        headers=me["headers"],
    )
    assert response.status_code == 202, response.text
    plan_id = response.json()["data"]["plan"]["id"]
    detail = await client.get(API + f"/study-plans/{plan_id}", headers=me["headers"])
    plan = detail.json()["data"]["plan"]
    assert plan["gap_summary"]["role_key"] == "algorithm"

    recommend = await client.get(
        API + "/learning/recommendations", headers=me["headers"]
    )
    assert recommend.status_code == 200, recommend.text
    data = recommend.json()["data"]
    assert data["reason"] == "DIRECTION_RESOURCES_PENDING"
    assert data["direction_status"] == "RESOURCE_PENDING"
    assert data["fallback"] is True
    assert data["items"], "回退也必须返回通用基础资源，不能是空数组"
    assert "补充中" in data["message"]
    assert any(
        item["resource"]["slug"] == "cs-fundamentals" for item in data["items"]
    )

    async with session_factory() as session:
        feedback = await session.scalar(
            select(LearningDemandFeedback).where(
                LearningDemandFeedback.target_job_title == "算法工程师"
            )
        )
    assert feedback is not None
    assert feedback.role_key == "algorithm"
    assert feedback.direction_status == "MATCHED"


async def test_admin_profile_and_feedback_api(client, session_factory, user_factory):
    await _seed_profile(
        session_factory,
        role_key="frontend",
        role_name="前端开发",
        aliases=["前端开发工程师"],
        skills=["Vue"],
    )
    admin = await user_factory(phone="13900000032")
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == admin["id"]))
        user.role = UserRole.SUPER_ADMIN
        await session.commit()

    listed = await client.get(
        API + "/learning/admin/job-profiles", headers=admin["headers"]
    )
    assert listed.status_code == 200
    assert any(
        item["role_key"] == "frontend" for item in listed.json()["data"]["items"]
    )

    updated = await client.patch(
        API + "/learning/admin/job-profiles/frontend",
        json={"skills": ["Vue", "JS"], "fallback_tags": ["数据结构"]},
        headers=admin["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["skills"] == ["Vue", "JavaScript"]

    feedback = await client.get(
        API + "/learning/admin/demand-feedback",
        headers=admin["headers"],
    )
    assert feedback.status_code == 200
