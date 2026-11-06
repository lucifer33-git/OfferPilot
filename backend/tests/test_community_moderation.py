"""社区隐式审核：模型 allow / 规则降级 / 拦截 / 留痕 / 评论计数（全离线）。"""

from __future__ import annotations

import json

from sqlalchemy import func, select

import ai.pipeline as ai_pipeline
from ai.providers.fake import ScriptedChatModel
from app.models import CommunityPost, ModerationRecord
from app.services import ai_config as ai_service
from app.services import ai_generation

API = "/api/v1"
POSTS = f"{API}/community/posts"
AI_CONFIG = f"{API}/ai/config"


def _no_probe(monkeypatch) -> None:
    async def _probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_service, "_probe", _probe)


def _fake_model(monkeypatch, responses: list[str]) -> ScriptedChatModel:
    fake = ScriptedChatModel(responses=responses)
    monkeypatch.setattr(ai_pipeline, "build_chat_model", lambda *_a, **_k: fake)
    return fake


async def _save_config(client, headers) -> None:
    response = await client.put(
        AI_CONFIG,
        json={
            "provider": "DeepSeek",
            "baseUrl": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "apiKey": "sk-test-moderation",
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text


async def _moderation_records(session_factory) -> list[ModerationRecord]:
    async with session_factory() as session:
        return list((await session.scalars(select(ModerationRecord))).all())


async def test_model_allow_publishes_and_keeps_audit(
    client, user_factory, session_factory, monkeypatch
):
    me = await user_factory(phone="13900000101", nickname="分享者")
    _no_probe(monkeypatch)
    await _save_config(client, me["headers"])
    _fake_model(
        monkeypatch,
        [
            json.dumps(
                {
                    "decision": "allow",
                    "reason_code": "OK",
                    "reason": "正常技术分享",
                    "categories": [],
                }
            )
        ],
    )

    response = await client.post(
        POSTS,
        json={
            "title": "秋招复盘",
            "body": "记录后端面试中的项目问题与复习计划。",
            "tags": ["面经"],
        },
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["moderation"]["decision"] == "allow"
    assert data["moderation"]["source"] == "llm"
    assert data["post"]["status"] == "PUBLISHED"
    assert data["post"]["author"]["name"] == "分享者"

    records = await _moderation_records(session_factory)
    assert len(records) == 1
    assert records[0].decision == "allow"
    assert records[0].content_id == data["moderation"]["audit_content_id"]


async def test_rule_flag_without_model_stores_pending(client, user_factory, session_factory):
    me = await user_factory(phone="13900000102", nickname="待审核用户")
    response = await client.post(
        POSTS,
        json={
            "title": "找学习搭子",
            "body": "可以加微信 13812345678 一起刷题。",
            "tags": [],
        },
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["moderation"]["decision"] == "flag"
    assert data["moderation"]["source"] == "rule"
    assert data["moderation"]["reason_code"] == "RULE_PII"
    assert data["post"]["status"] == "PENDING"

    # 访客看不到待审帖
    listing = await client.get(POSTS)
    assert listing.json()["data"]["total"] == 0

    # 作者本人刷新后仍能看到自己的待审帖，并带审核状态
    own_listing = await client.get(POSTS, headers=me["headers"])
    own_body = own_listing.json()["data"]
    assert own_body["total"] == 1
    assert own_body["list"][0]["id"] == data["post"]["id"]
    assert own_body["list"][0]["status"] == "PENDING"

    # 他人看不到
    other = await user_factory(phone="13900000109", nickname="路人")
    other_listing = await client.get(POSTS, headers=other["headers"])
    assert other_listing.json()["data"]["total"] == 0

    # 详情同样只对作者本人可见
    own_detail = await client.get(f"{POSTS}/{data['post']['id']}", headers=me["headers"])
    assert own_detail.status_code == 200
    assert own_detail.json()["data"]["status"] == "PENDING"
    other_detail = await client.get(
        f"{POSTS}/{data['post']['id']}", headers=other["headers"]
    )
    assert other_detail.status_code == 404

    records = await _moderation_records(session_factory)
    assert len(records) == 1
    assert records[0].decision == "flag"
    assert "13812345678" not in (records[0].excerpt or "")


async def test_rule_block_rejects_without_persisting_post(client, user_factory, session_factory):
    me = await user_factory(phone="13900000103", nickname="违规用户")
    response = await client.post(
        POSTS,
        json={
            "title": "兼职机会",
            "body": "刷单返利，日结，先到先得。",
            "tags": [],
        },
        headers=me["headers"],
    )
    assert response.status_code == 422, response.text
    assert response.json()["code"] == 80003

    async with session_factory() as session:
        post_total = (
            await session.scalar(select(func.count()).select_from(CommunityPost))
        ) or 0
    assert post_total == 0

    records = await _moderation_records(session_factory)
    assert len(records) == 1
    assert records[0].decision == "block"
    assert records[0].reason_code == "FRAUD"


async def test_rule_allow_without_model_publishes(client, user_factory):
    me = await user_factory(phone="13900000104", nickname="普通用户")
    response = await client.post(
        POSTS,
        json={
            "title": "算法面试怎么准备",
            "body": "想听听大家刷题和项目复盘的节奏安排。",
            "tags": ["求职"],
        },
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["moderation"]["decision"] == "allow"
    assert data["moderation"]["source"] == "rule"
    assert data["post"]["status"] == "PUBLISHED"

    listing = await client.get(POSTS, params={"page": 1, "pageSize": 5})
    body = listing.json()["data"]
    assert body["total"] == 1
    assert body["pageSize"] == 5
    assert body["list"][0]["title"] == "算法面试怎么准备"
    assert body["list"][0]["repliesCount"] == 0


async def test_invalid_model_output_degrades_to_rule_and_still_publishes(
    client, user_factory, monkeypatch, session_factory
):
    me = await user_factory(phone="13900000105", nickname="降级用户")
    _no_probe(monkeypatch)
    await _save_config(client, me["headers"])
    _fake_model(monkeypatch, ["not-a-valid-verdict"])

    response = await client.post(
        POSTS,
        json={
            "title": "数据库索引经验",
            "body": "分享一次慢查询排查和索引调整的过程。",
            "tags": ["技术"],
        },
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["moderation"]["decision"] == "allow"
    assert data["moderation"]["source"] == "rule"
    assert data["moderation"]["error_kind"] == "output_validation_failed"
    assert data["post"]["status"] == "PUBLISHED"

    records = await _moderation_records(session_factory)
    assert len(records) == 1
    assert records[0].source == "rule"
    assert records[0].error_kind == "output_validation_failed"


async def test_pipeline_init_failure_degrades_to_rule(client, user_factory, monkeypatch):
    me = await user_factory(phone="13900000107", nickname="配置异常用户")

    async def _boom(*_args, **_kwargs):
        raise RuntimeError("broken config")

    monkeypatch.setattr(ai_generation, "create_pipeline", _boom)

    response = await client.post(
        POSTS,
        json={
            "title": "模型配置异常测试",
            "body": "配置异常时仍应允许正常的技术分享发布。",
            "tags": [],
        },
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["moderation"]["decision"] == "allow"
    assert data["moderation"]["source"] == "rule"
    assert data["moderation"]["error_kind"] == "llm_error"
    assert data["post"]["status"] == "PUBLISHED"


async def test_comment_moderation_updates_reply_count_only_for_published(
    client, user_factory, session_factory
):
    me = await user_factory(phone="13900000106", nickname="评论用户")
    post_response = await client.post(
        POSTS,
        json={
            "title": "一起准备秋招",
            "body": "记录每天的学习进度，互相监督。",
            "tags": [],
        },
        headers=me["headers"],
    )
    assert post_response.status_code == 201, post_response.text
    post = post_response.json()["data"]["post"]

    comment = await client.post(
        f"{POSTS}/{post['id']}/comments",
        json={"content": "感谢分享，SQL 部分很有帮助。"},
        headers=me["headers"],
    )
    assert comment.status_code == 201, comment.text
    assert comment.json()["data"]["comment"]["status"] == "PUBLISHED"

    detail = await client.get(f"{POSTS}/{post['id']}")
    assert detail.status_code == 200, detail.text
    detail_data = detail.json()["data"]
    assert detail_data["repliesCount"] == 1
    assert len(detail_data["replies"]) == 1
    assert detail_data["replies"][0]["content"] == "感谢分享，SQL 部分很有帮助。"

    blocked = await client.post(
        f"{POSTS}/{post['id']}/comments",
        json={"content": "刷单返利，日结。"},
        headers=me["headers"],
    )
    assert blocked.status_code == 422, blocked.text
    assert blocked.json()["code"] == 80003

    detail_again = await client.get(f"{POSTS}/{post['id']}")
    assert detail_again.json()["data"]["repliesCount"] == 1
    records = await _moderation_records(session_factory)
    assert [item.content_type for item in records] == ["POST", "COMMENT", "COMMENT"]
