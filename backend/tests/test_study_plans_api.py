"""学习规划接口：生成、列表、详情、任务状态、归属校验。"""

from __future__ import annotations

from httpx import AsyncClient

API = "/api/v1/study-plans"


async def test_study_plan_requires_auth(client: AsyncClient, market):
    response = await client.post(API, json={"target_job_id": "job-001"})
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_create_plan_with_skill_gaps(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000020")
    await client.put(
        "/api/v1/users/me/skills",
        json={"skills": [{"name": "Python", "level": "INTERMEDIATE"}]},
        headers=me["headers"],
    )
    response = await client.post(
        API,
        json={"target_job_id": "job-001", "horizon_weeks": 4},
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    plan = response.json()["data"]["plan"]
    assert plan["target_job_id"] == "job-001"
    assert plan["generated_by"] == "rule-based"
    assert plan["gap_summary"]["gap_count"] >= 1
    assert len(plan["tasks"]) >= 1
    assert plan["progress"]["total"] == len(plan["tasks"])
    assert plan["progress"]["done"] == 0


async def test_list_and_detail(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000021")
    created = await client.post(
        API, json={"target_job_id": "job-001"}, headers=me["headers"]
    )
    plan_id = created.json()["data"]["plan"]["id"]

    listed = await client.get(API, headers=me["headers"])
    assert listed.status_code == 200
    assert listed.json()["data"]["total"] == 1

    detail = await client.get(f"{API}/{plan_id}", headers=me["headers"])
    assert detail.status_code == 200
    assert detail.json()["data"]["plan"]["id"] == plan_id


async def test_update_task_status(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000022")
    created = await client.post(
        API, json={"target_job_id": "job-001"}, headers=me["headers"]
    )
    plan = created.json()["data"]["plan"]
    task_id = plan["tasks"][0]["id"]

    response = await client.patch(
        f"{API}/{plan['id']}/tasks/{task_id}",
        json={"status": "DONE"},
        headers=me["headers"],
    )
    assert response.status_code == 200
    task = response.json()["data"]["task"]
    assert task["status"] == "DONE"
    assert task["completed_at"] is not None

    invalid = await client.patch(
        f"{API}/{plan['id']}/tasks/{task_id}",
        json={"status": "UNKNOWN"},
        headers=me["headers"],
    )
    assert invalid.status_code == 422


async def test_plan_not_found_for_other_user(client: AsyncClient, market, user_factory):
    owner = await user_factory(phone="13900000023")
    other = await user_factory(phone="13900000024")
    created = await client.post(
        API, json={"target_job_id": "job-001"}, headers=owner["headers"]
    )
    plan_id = created.json()["data"]["plan"]["id"]

    response = await client.get(f"{API}/{plan_id}", headers=other["headers"])
    assert response.status_code == 404
    assert response.json()["code"] == 10002


async def test_create_plan_invalid_job(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000025")
    response = await client.post(
        API, json={"target_job_id": "not-exist"}, headers=me["headers"]
    )
    assert response.status_code == 404
    assert response.json()["code"] == 40001


async def test_create_plan_generic_without_job(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000026")
    response = await client.post(API, json={}, headers=me["headers"])
    assert response.status_code == 201
    plan = response.json()["data"]["plan"]
    assert plan["target_job_title"] == ""
    assert len(plan["tasks"]) >= 1
