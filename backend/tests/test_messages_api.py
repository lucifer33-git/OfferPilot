"""私信接口：会话创建、发送、倒序分页、已读、归属隔离。"""

from __future__ import annotations

from httpx import AsyncClient

API = "/api/v1/conversations"


async def test_messaging_requires_auth(client: AsyncClient):
    response = await client.get(API)
    assert response.status_code == 401
    assert response.json()["code"] == 20001


async def test_create_send_list_and_read(client: AsyncClient, user_factory):
    alice = await user_factory(phone="13900000030", nickname="Alice")
    bob = await user_factory(phone="13900000031", nickname="Bob")

    created = await client.post(
        API, json={"peer_user_id": bob["id"]}, headers=alice["headers"]
    )
    assert created.status_code == 200, created.text
    conversation = created.json()["data"]["conversation"]
    assert conversation["peer"]["nickname"] == "Bob"

    sent = await client.post(
        f"{API}/{conversation['id']}/messages",
        json={"body": "你好，想请教一下岗位问题"},
        headers=alice["headers"],
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["data"]["message"]["is_mine"] is True

    second = await client.post(
        f"{API}/{conversation['id']}/messages",
        json={"body": "当然可以"},
        headers=bob["headers"],
    )
    assert second.status_code == 201

    # 倒序分页：最新一条在最前
    listed = await client.get(
        f"{API}/{conversation['id']}/messages",
        params={"page": 1, "page_size": 10},
        headers=alice["headers"],
    )
    assert listed.status_code == 200
    items = listed.json()["data"]["items"]
    assert items[0]["body"] == "当然可以"
    assert items[0]["is_mine"] is False

    # Alice 有 1 条未读；已读后归零
    conversations = await client.get(API, headers=alice["headers"])
    assert conversations.status_code == 200
    assert conversations.json()["data"]["items"][0]["unread_count"] == 1
    read = await client.post(f"{API}/{conversation['id']}/read", headers=alice["headers"])
    assert read.status_code == 200
    assert read.json()["data"]["unread_count"] == 0
    conversations = await client.get(API, headers=alice["headers"])
    assert conversations.json()["data"]["items"][0]["unread_count"] == 0


async def test_open_existing_conversation_is_idempotent(
    client: AsyncClient, user_factory
):
    alice = await user_factory(phone="13900000032")
    bob = await user_factory(phone="13900000033")
    first = await client.post(API, json={"peer_user_id": bob["id"]}, headers=alice["headers"])
    second = await client.post(API, json={"peer_user_id": bob["id"]}, headers=alice["headers"])
    assert first.json()["data"]["conversation"]["id"] == second.json()["data"]["conversation"]["id"]

    # 反向创建也命中同一条会话
    reverse = await client.post(API, json={"peer_user_id": alice["id"]}, headers=bob["headers"])
    assert (
        reverse.json()["data"]["conversation"]["id"]
        == first.json()["data"]["conversation"]["id"]
    )


async def test_cannot_read_other_users_conversation(client: AsyncClient, user_factory):
    alice = await user_factory(phone="13900000034")
    bob = await user_factory(phone="13900000035")
    carol = await user_factory(phone="13900000036")
    created = await client.post(API, json={"peer_user_id": bob["id"]}, headers=alice["headers"])
    conversation_id = created.json()["data"]["conversation"]["id"]

    response = await client.get(
        f"{API}/{conversation_id}/messages", headers=carol["headers"]
    )
    assert response.status_code == 404
    assert response.json()["code"] == 10002

    send = await client.post(
        f"{API}/{conversation_id}/messages",
        json={"body": "越权消息"},
        headers=carol["headers"],
    )
    assert send.status_code == 404


async def test_self_conversation_rejected(client: AsyncClient, user_factory):
    alice = await user_factory(phone="13900000037")
    response = await client.post(API, json={"peer_user_id": alice["id"]}, headers=alice["headers"])
    assert response.status_code == 422
    assert response.json()["code"] == 10001


async def test_peer_not_found(client: AsyncClient, user_factory):
    alice = await user_factory(phone="13900000038")
    response = await client.post(
        API, json={"peer_user_id": "not-exist"}, headers=alice["headers"]
    )
    assert response.status_code == 404
    assert response.json()["code"] == 30002


async def test_empty_message_rejected(client: AsyncClient, user_factory):
    alice = await user_factory(phone="13900000039")
    bob = await user_factory(phone="13900000040")
    created = await client.post(API, json={"peer_user_id": bob["id"]}, headers=alice["headers"])
    conversation_id = created.json()["data"]["conversation"]["id"]

    response = await client.post(
        f"{API}/{conversation_id}/messages",
        json={"body": "   "},
        headers=alice["headers"],
    )
    assert response.status_code == 422
