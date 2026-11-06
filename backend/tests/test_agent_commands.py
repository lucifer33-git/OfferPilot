"""知识库与命令入口：离线、无 BYOK 也必须可用。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.models import AgentKnowledgeEntry, UserSkill
from app.services import agent_knowledge

API = "/api/v1"
COMMANDS = f"{API}/agent/commands"


async def test_help_works_without_login_and_model(client):
    response = await client.post(COMMANDS, json={"command": "/help"})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["intent"] == "help"
    assert data["model_used"] is False
    names = {item["name"] for item in data["skills"]}
    assert {"help", "gaps", "metric", "resources"} <= names
    assert all(item["usage"].startswith("/") for item in data["skills"])
    assert data["entries"] == []


async def test_metric_and_resources_hit_local_knowledge(client):
    metric = await client.post(COMMANDS, json={"command": "/metric 薪资"})
    assert metric.status_code == 200, metric.text
    metric_data = metric.json()["data"]
    assert metric_data["model_used"] is False
    assert any(item["slug"] == "data-salary" for item in metric_data["entries"])
    assert "来源未公开" in metric_data["answer"]

    resources = await client.post(COMMANDS, json={"command": "/resources SQL"})
    assert resources.status_code == 200, resources.text
    resource_data = resources.json()["data"]
    assert any(item["slug"] == "learn-sql" for item in resource_data["entries"])
    assert "SQL" in resource_data["answer"]


async def test_gaps_uses_profile_and_job_without_model(
    client, user_factory, market, session_factory
):
    me = await user_factory(phone="13900000071", nickname="缺口用户")
    async with session_factory() as session:
        session.add(
            UserSkill(
                user_id=me["id"],
                skill_code="SK001",
                skill_name="Python",
                level="BEGINNER",
            )
        )
        await session.commit()

    response = await client.post(
        COMMANDS, json={"command": "/gaps job-001"}, headers=me["headers"]
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["intent"] == "gaps"
    assert data["model_used"] is False
    assert data["data"]["target_job"]["id"] == "job-001"
    assert data["data"]["total"] == 2
    assert data["data"]["matched"] == 0
    assert {item["skill_name"] for item in data["data"]["gaps"]} == {"Python", "SQL"}


async def test_gaps_requires_login(client):
    response = await client.post(COMMANDS, json={"command": "/gaps job-001"})
    assert response.status_code == 401, response.text
    assert response.json()["code"] == 20001


async def test_unknown_command_returns_readable_error(client):
    response = await client.post(COMMANDS, json={"command": "/unknown"})
    assert response.status_code == 422, response.text
    assert response.json()["code"] == 10010
    assert "/help" in response.json()["message"]


async def test_knowledge_seed_is_idempotent(session_factory):
    async with session_factory() as session:
        first = await agent_knowledge.ensure_seeded(session)
        assert first == len(agent_knowledge.SEED_ENTRIES)
        second = await agent_knowledge.ensure_seeded(session)
        assert second == 0
        total = (
            await session.scalar(select(func.count()).select_from(AgentKnowledgeEntry))
        ) or 0
        assert total == len(agent_knowledge.SEED_ENTRIES)
