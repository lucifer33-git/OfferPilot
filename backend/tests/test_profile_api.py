"""画像与额度接口：成功路径 + 未登录 / 参数非法 / 越权 / 资源不存在。"""

from __future__ import annotations

from httpx import AsyncClient

API = "/api/v1/users/me"


async def test_profile_requires_auth(client: AsyncClient):
    response = await client.get(API)
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_update_and_read_profile(client: AsyncClient, user_factory):
    me = await user_factory(phone="13900000001")
    response = await client.get(API, headers=me["headers"])
    assert response.status_code == 200
    assert response.json()["data"]["user"]["phone"] == "139****0001"

    # 学校由注册邀请码决定，不属于可写字段：这里只提交普通资料字段
    payload = {
        "major": "信息管理与信息系统",
        "degree": "BACHELOR",
        "graduation_year": 2026,
        "city": "上海",
        "target_job_titles": ["后端开发工程师"],
        "target_industries": ["INT001"],
    }
    updated = await client.patch(API, json=payload, headers=me["headers"])
    assert updated.status_code == 200, updated.text
    user = updated.json()["data"]["user"]
    assert user["school"] == "上海财经大学"
    assert user["school_code"] == "SUFE"
    assert user["target_job_titles"] == ["后端开发工程师"]
    assert user["profile_completeness"] > 0


async def test_update_profile_invalid_degree(client: AsyncClient, user_factory):
    me = await user_factory()
    response = await client.patch(
        API, json={"degree": "PHD"}, headers=me["headers"]
    )
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_education_and_project_crud(client: AsyncClient, user_factory):
    me = await user_factory(phone="13900000002")
    education = {
        "school": "上海财经大学",
        "major": "计算机科学与技术",
        "degree": "BACHELOR",
        "start_date": "2022-09-01",
        "end_date": "2026-06-30",
        "gpa": 3.6,
    }
    created = await client.post(
        f"{API}/educations", json=education, headers=me["headers"]
    )
    assert created.status_code == 201, created.text
    education_id = created.json()["data"]["education"]["id"]

    listed = await client.get(f"{API}/educations", headers=me["headers"])
    assert listed.status_code == 200
    assert len(listed.json()["data"]["items"]) == 1

    patched = await client.patch(
        f"{API}/educations/{education_id}",
        json={"gpa": 3.8},
        headers=me["headers"],
    )
    assert patched.status_code == 200
    assert patched.json()["data"]["education"]["gpa"] == 3.8

    project = {
        "name": "OfferPilot 求职助手",
        "role": "后端负责人",
        "start_date": "2025-09-01",
        "tech_stack": ["FastAPI", "SQLAlchemy"],
        "highlights": ["接口 P95 延迟 < 200ms"],
    }
    project_response = await client.post(
        f"{API}/projects", json=project, headers=me["headers"]
    )
    assert project_response.status_code == 201, project_response.text
    project_id = project_response.json()["data"]["project"]["id"]

    deleted = await client.delete(
        f"{API}/projects/{project_id}", headers=me["headers"]
    )
    assert deleted.status_code == 204

    deleted_education = await client.delete(
        f"{API}/educations/{education_id}", headers=me["headers"]
    )
    assert deleted_education.status_code == 204


async def test_education_invalid_dates(client: AsyncClient, user_factory):
    me = await user_factory(phone="13900000003")
    response = await client.post(
        f"{API}/educations",
        json={
            "school": "上海财经大学",
            "major": "金融学",
            "degree": "MASTER",
            "start_date": "2024-09-01",
            "end_date": "2026-06-30",
            "is_current": True,
        },
        headers=me["headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_cannot_modify_other_users_education(client: AsyncClient, user_factory):
    owner = await user_factory(phone="13900000004")
    other = await user_factory(phone="13900000005")
    created = await client.post(
        f"{API}/educations",
        json={
            "school": "上海财经大学",
            "major": "统计学",
            "degree": "BACHELOR",
            "start_date": "2022-09-01",
            "end_date": "2026-06-30",
        },
        headers=owner["headers"],
    )
    education_id = created.json()["data"]["education"]["id"]

    response = await client.patch(
        f"{API}/educations/{education_id}",
        json={"gpa": 4.0},
        headers=other["headers"],
    )
    assert response.status_code == 404
    assert response.json()["code"] == 10002


async def test_skills_replace_and_quota(client: AsyncClient, user_factory):
    me = await user_factory(phone="13900000006")
    response = await client.put(
        f"{API}/skills",
        json={"skills": [{"name": "Python", "level": "INTERMEDIATE"}]},
        headers=me["headers"],
    )
    assert response.status_code == 200
    assert response.json()["data"]["skills"][0]["name"] == "Python"

    invalid = await client.put(
        f"{API}/skills",
        json={"skills": [{"name": "Python", "level": "EXPERT"}]},
        headers=me["headers"],
    )
    assert invalid.status_code == 422

    quota = await client.get(f"{API}/quota", headers=me["headers"])
    assert quota.status_code == 200
    data = quota.json()["data"]["quota"]
    assert data["entitlement_type"] == "STANDARD"
    assert data["quota_remaining"] == 10
    assert data["unlimited"] is False


async def test_quota_requires_auth(client: AsyncClient):
    response = await client.get(f"{API}/quota")
    assert response.status_code == 401
