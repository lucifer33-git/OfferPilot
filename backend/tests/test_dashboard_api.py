"""看板接口：真实聚合数据 + 采集元信息 + 访客/登录差异 + 参数校验。"""

from __future__ import annotations

from httpx import AsyncClient

API = "/api/v1"


async def test_dashboard_guest(client: AsyncClient, market):
    response = await client.get(f"{API}/dashboard")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["metrics"]["published_jobs"] >= 3
    assert data["metrics"]["sample_size"] >= 3
    assert data["market_meta"]["sample_size"] >= 3
    assert data["market_meta"]["source"]
    assert data["market_meta"]["source_note"]
    assert "profile" not in data
    assert len(data["recommended_jobs"]) >= 1
    assert data["market_meta"]["denominator"] == 3
    assert set(data["breakdowns"]) == {
        "city",
        "job_type",
        "identity",
        "education",
        "major",
        "skill",
    }
    assert data["breakdowns"]["city"][0]["key"] == "上海"
    assert data["breakdowns"]["job_type"][0] == {
        "key": "技术研发",
        "job_count": 2,
        "sample_size": 2,
        "ratio": 0.6667,
        "avg_salary_min": None,
        "avg_salary_max": None,
    }


async def test_dashboard_logged_in_includes_profile(client: AsyncClient, market, user_factory):
    me = await user_factory(phone="13900000010")
    await client.patch(
        f"{API}/users/me",
        json={"city": "上海", "target_job_titles": ["后端开发工程师"]},
        headers=me["headers"],
    )
    response = await client.get(f"{API}/dashboard", headers=me["headers"])
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["profile"]["city"] == "上海"
    assert len(data["recommended_jobs"]) >= 1


async def test_market_breakdown(client: AsyncClient, market):
    response = await client.get(
        f"{API}/dashboard/market", params={"dimension": "city"}
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["dimension"] == "city"
    assert data["market_meta"]["sample_size"] >= 3
    keys = {item["key"] for item in data["items"]}
    assert "上海" in keys


async def test_market_breakdown_new_dimensions(client: AsyncClient, market):
    for dimension, expected, ratio in (
        ("job_type", "技术研发", 0.6667),
        ("identity", "应届", 1.0),
        ("skill", "Python", 0.6667),
    ):
        response = await client.get(
            f"{API}/dashboard/market", params={"dimension": dimension}
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["items"][0]["key"] == expected
        assert data["items"][0]["ratio"] == ratio
        assert data["total"] == 3

    # 数据集没有行业字段：显式返回空列表，而不是报错或编造
    response = await client.get(
        f"{API}/dashboard/market", params={"dimension": "industry"}
    )
    assert response.json()["data"]["items"] == []


async def test_market_breakdown_invalid_dimension(client: AsyncClient, market):
    response = await client.get(
        f"{API}/dashboard/market", params={"dimension": "unknown"}
    )
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_market_breakdown_limit_cap(client: AsyncClient, market):
    response = await client.get(
        f"{API}/dashboard/market", params={"dimension": "industry", "limit": 51}
    )
    assert response.status_code == 422
