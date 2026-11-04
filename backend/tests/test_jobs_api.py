"""岗位与公司接口：分页 / 筛选 / 关键词 / 详情 / 异常。"""

from __future__ import annotations

from httpx import AsyncClient

API = "/api/v1"


async def test_list_jobs_success_with_market_meta(client: AsyncClient, market):
    response = await client.get(f"{API}/jobs")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["total"] == 3
    assert len(data["items"]) == 3
    meta = data["market_meta"]
    assert meta["sample_size"] >= 3
    assert meta["collected_at"] is not None
    assert meta["source_note"]


async def test_list_jobs_filters(client: AsyncClient, market):
    by_city = await client.get(f"{API}/jobs", params={"city": "上海"})
    assert by_city.status_code == 200
    assert all(item["city"] == "上海" for item in by_city.json()["data"]["items"])

    by_skill = await client.get(f"{API}/jobs", params={"skill": "Python"})
    assert by_skill.status_code == 200
    ids = {item["id"] for item in by_skill.json()["data"]["items"]}
    assert "job-001" in ids
    assert "job-002" not in ids

    by_education = await client.get(
        f"{API}/jobs", params={"education_required": "MASTER"}
    )
    assert by_education.status_code == 200
    assert {item["id"] for item in by_education.json()["data"]["items"]} == {"job-002"}

    by_keyword = await client.get(f"{API}/jobs", params={"q": "数据"})
    assert by_keyword.status_code == 200
    assert {item["id"] for item in by_keyword.json()["data"]["items"]} >= {"job-003"}


async def test_list_jobs_pagination(client: AsyncClient, market):
    response = await client.get(f"{API}/jobs", params={"page": 2, "page_size": 2})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["page"] == 2
    assert data["page_size"] == 2
    assert data["has_next"] is False


async def test_list_jobs_invalid_page_size(client: AsyncClient, market):
    response = await client.get(f"{API}/jobs", params={"page_size": 101})
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_list_jobs_invalid_salary_range(client: AsyncClient, market):
    response = await client.get(
        f"{API}/jobs", params={"salary_min": 40000, "salary_max": 20000}
    )
    assert response.status_code == 422
    assert response.json()["code"] == 40002


async def test_job_detail_and_not_found(client: AsyncClient, market):
    response = await client.get(f"{API}/jobs/job-001")
    assert response.status_code == 200
    job = response.json()["data"]["job"]
    assert job["title"] == "后端开发工程师"
    assert job["company"]["name"] == "星海科技"

    missing = await client.get(f"{API}/jobs/not-exist")
    assert missing.status_code == 404
    assert missing.json()["code"] == 40001


async def test_company_info_and_not_found(client: AsyncClient, market):
    response = await client.get(f"{API}/companies/company-001")
    assert response.status_code == 200
    assert response.json()["data"]["company"]["name"] == "星海科技"

    missing = await client.get(f"{API}/companies/not-exist")
    assert missing.status_code == 404
    assert missing.json()["code"] == 10002


async def test_invalid_token_is_rejected_for_public_endpoint(client: AsyncClient, market):
    response = await client.get(
        f"{API}/jobs", headers={"Authorization": "Bearer invalid-token"}
    )
    assert response.status_code == 401
