"""个人资料城市校验：名单接口、归一化、非法输入与清空（全离线）。"""

from __future__ import annotations

API = "/api/v1"
ME = f"{API}/users/me"
CITIES = f"{API}/meta/cities"

COMMON_CITIES = ("上海", "杭州", "恩施土家族苗族自治州", "香港", "昆山")


async def test_city_list_is_public_and_complete(client):
    response = await client.get(CITIES)
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["count"] == len(data["cities"])
    assert data["count"] >= 700
    # 稳定排序，前端可直接用于本地过滤
    assert data["cities"] == sorted(data["cities"])
    assert set(COMMON_CITIES) <= set(data["cities"])
    assert "纽约" not in data["cities"]
    assert "广阳区" not in data["cities"]
    assert data["source_note"]


async def test_profile_city_accepts_and_normalizes_valid_names(client, user_factory):
    user = await user_factory(phone="13900000401", nickname="城市测试")
    headers = user["headers"]

    cases = [
        ("上海", "上海"),
        ("杭州市", "杭州"),
        (" 杭州市 ", "杭州"),
        ("恩施土家族苗族自治州", "恩施土家族苗族自治州"),
        ("香港特别行政区", "香港"),
        ("昆山市", "昆山"),
    ]
    for raw, expected in cases:
        response = await client.patch(ME, json={"city": raw}, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["data"]["user"]["city"] == expected

    stored = await client.get(ME, headers=headers)
    assert stored.json()["data"]["user"]["city"] == "昆山"


async def test_invalid_city_is_rejected_and_keeps_previous_value(client, user_factory):
    user = await user_factory(phone="13900000402", nickname="城市测试二")
    headers = user["headers"]

    saved = await client.patch(ME, json={"city": "上海"}, headers=headers)
    assert saved.status_code == 200, saved.text

    for bad in ("纽约", "北京上海", "广阳区", "上海市浦东新区", "123"):
        response = await client.patch(ME, json={"city": bad}, headers=headers)
        assert response.status_code == 422, (bad, response.text)
        body = response.json()
        assert body["code"] == 10011
        assert "城市" in body["message"]

    unchanged = await client.get(ME, headers=headers)
    assert unchanged.json()["data"]["user"]["city"] == "上海"


async def test_empty_city_clears_value(client, user_factory):
    user = await user_factory(phone="13900000403", nickname="城市测试三")
    headers = user["headers"]

    await client.patch(ME, json={"city": "上海"}, headers=headers)
    cleared = await client.patch(ME, json={"city": ""}, headers=headers)
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["data"]["user"]["city"] == ""

    # 不传 city 时保持现值，不会被校验或清空
    untouched = await client.patch(ME, json={"city": "上海"}, headers=headers)
    assert untouched.json()["data"]["user"]["city"] == "上海"
    other = await client.patch(ME, json={"nickname": "城市测试三甲"}, headers=headers)
    assert other.json()["data"]["user"]["city"] == "上海"
