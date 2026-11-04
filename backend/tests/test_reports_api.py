"""求职报告接口：任务创建、轮询、详情、历史、幂等与归属。"""

from __future__ import annotations

from httpx import AsyncClient

from app.core.config import settings

API = "/api/v1/reports"


async def _prepare(monkeypatch):
    # 测试聚焦任务链路，资料门槛由产品规则决定，先通过配置关闭
    monkeypatch.setattr(settings, "report_require_education", False)
    monkeypatch.setattr(settings, "report_require_project", False)


async def test_report_requires_auth(client: AsyncClient):
    response = await client.get(API)
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_create_poll_and_list(client: AsyncClient, market, user_factory, monkeypatch):
    await _prepare(monkeypatch)
    me = await user_factory(phone="13900000050")

    created = await client.post(
        API,
        json={"target_job_id": "job-001", "focus": ["SKILL_GAP", "INTERVIEW"]},
        headers={**me["headers"], "Idempotency-Key": "report-key-0001"},
    )
    assert created.status_code == 202, created.text
    data = created.json()["data"]
    assert data["status"] == "SUCCEEDED"
    assert data["quota_remaining"] == 9

    report_id = data["report_id"]
    detail = await client.get(f"{API}/{report_id}", headers=me["headers"])
    assert detail.status_code == 200
    report = detail.json()["data"]["report"]
    assert report["status"] == "SUCCEEDED"
    assert report["content"]["summary"]
    assert report["content"]["dimensions"]

    listed = await client.get(API, headers=me["headers"])
    assert listed.status_code == 200
    assert listed.json()["data"]["total"] == 1


async def test_idempotent_create_does_not_consume_quota_twice(
    client: AsyncClient, market, user_factory, monkeypatch
):
    await _prepare(monkeypatch)
    me = await user_factory(phone="13900000051")
    payload = {"target_job_id": "job-001"}
    headers = {**me["headers"], "Idempotency-Key": "report-key-0002"}

    first = await client.post(API, json=payload, headers=headers)
    second = await client.post(API, json=payload, headers=headers)
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["data"]["report_id"] == second.json()["data"]["report_id"]
    assert second.json()["data"]["quota_remaining"] == 9

    different = await client.post(
        API,
        json={"target_job_id": "job-001", "focus": ["SALARY"]},
        headers=headers,
    )
    assert different.status_code == 409
    assert different.json()["code"] == 10005


async def test_report_missing_idempotency_key(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000052")
    response = await client.post(
        API, json={"target_job_id": "job-001"}, headers=me["headers"]
    )
    assert response.status_code == 422


async def test_report_not_found_for_other_user(
    client: AsyncClient, market, user_factory, monkeypatch
):
    await _prepare(monkeypatch)
    owner = await user_factory(phone="13900000053")
    other = await user_factory(phone="13900000054")
    created = await client.post(
        API,
        json={"target_job_id": "job-001"},
        headers={**owner["headers"], "Idempotency-Key": "report-key-0003"},
    )
    report_id = created.json()["data"]["report_id"]

    response = await client.get(f"{API}/{report_id}", headers=other["headers"])
    assert response.status_code == 404
    assert response.json()["code"] == 50001


async def test_report_invalid_job(client: AsyncClient, market, user_factory, monkeypatch):
    await _prepare(monkeypatch)
    me = await user_factory(phone="13900000055")
    response = await client.post(
        API,
        json={"target_job_id": "not-exist"},
        headers={**me["headers"], "Idempotency-Key": "report-key-0004"},
    )
    assert response.status_code == 404
    assert response.json()["code"] == 40001
