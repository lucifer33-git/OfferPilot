"""BYOK 接线：配置契约、岗位市场适配、报告/规划真实调用与降级（全离线）。"""

from __future__ import annotations

import json

from sqlalchemy import select

import ai.pipeline as ai_pipeline
from ai.providers.fake import ScriptedChatModel
from app.core.config import settings
from app.models import UserAIConfig
from app.services import ai_config as ai_service
from app.services.ai_job_market import DatabaseJobMarketSource

API = "/api/v1"
AI_CONFIG = f"{API}/ai/config"

VALID_REPORT = json.dumps(
    {
        "summary": "BYOK 生成的测试报告",
        "match_score": 88,
        "dimensions": [{"name": "专业技能", "score": 88, "comment": "模型自评"}],
        "skill_gaps": [],
        "action_plan": [{"phase": "第 1 周", "actions": ["练习 SQL"]}],
        "salary_insight": {
            "city": "上海",
            "min": 1000,
            "p50": 2000,
            "max": 3000,
            "sample_size": 99,
            "is_estimated": False,
        },
        "risk_notes": [],
        "citations": [{"source": "job_market", "ref": "market:stats", "snippet": "stats"}],
        "is_placeholder": False,
        "generated_by": "llm",
    },
    ensure_ascii=False,
)

VALID_PLAN = json.dumps(
    {
        "goal": "补齐 SQL 与项目复盘",
        "total_weeks": 4,
        "phases": [
            {
                "week_range": "第 1–2 周",
                "focus": "SQL 进阶",
                "tasks": [
                    {
                        "title": "完成 SQL 窗口函数练习",
                        "skill": "SQL",
                        "estimated_hours": 4,
                        "success_criteria": "能独立写出 3 个窗口函数查询",
                    }
                ],
                "milestone": "提交一份 SQL 练习仓库",
            }
        ],
        "resources": [],
        "citations": [{"source": "job_market", "ref": "market:stats", "snippet": "stats"}],
        "is_placeholder": False,
        "generated_by": "llm",
    },
    ensure_ascii=False,
)


def _fake_probe(monkeypatch):
    async def _probe(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ai_service, "_probe", _probe)


def _fake_model(monkeypatch, responses: list[str]) -> ScriptedChatModel:
    fake = ScriptedChatModel(responses=responses)
    monkeypatch.setattr(ai_pipeline, "build_chat_model", lambda *_a, **_k: fake)
    return fake


async def _save_deepseek_config(client, headers, api_key: str = "sk-test-abcd"):
    return await client.put(
        AI_CONFIG,
        json={
            "provider": "DeepSeek",
            "baseUrl": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "apiKey": api_key,
        },
        headers=headers,
    )


async def test_ai_config_accepts_frontend_camel_case_and_returns_tail(
    client, user_factory, monkeypatch
):
    _fake_probe(monkeypatch)
    me = await user_factory(phone="13900000080")

    saved = await _save_deepseek_config(client, me["headers"])
    assert saved.status_code == 200, saved.text
    data = saved.json()["data"]
    assert data["provider"] == "deepseek"
    assert data["baseUrl"] == "https://api.deepseek.com/v1"
    assert data["model"] == "deepseek-chat"
    assert data["apiKeyTail"] == "abcd"
    assert data["updatedAt"]
    assert "sk-test-abcd" not in saved.text

    # 前端留空 apiKey 时沿用已保存密钥
    again = await client.put(
        AI_CONFIG,
        json={
            "provider": "DeepSeek",
            "baseUrl": data["baseUrl"],
            "model": "deepseek-chat",
            "apiKey": "",
        },
        headers=me["headers"],
    )
    assert again.status_code == 200, again.text
    assert again.json()["data"]["apiKeyTail"] == "abcd"

    fetched = await client.get(AI_CONFIG, headers=me["headers"])
    assert fetched.json()["data"]["model"] == "deepseek-chat"

    tested = await client.post(
        f"{API}/ai/test",
        json={
            "provider": "Ollama",
            "baseUrl": "http://127.0.0.1:11434/v1",
            "model": "qwen2.5:7b",
            "apiKey": "",
        },
        headers=me["headers"],
    )
    assert tested.status_code == 200, tested.text
    body = tested.json()["data"]
    assert body["ok"] is True
    assert body["latencyMs"] >= 0
    assert body["models"] == ["qwen2.5:7b"]


async def test_database_job_market_source_reads_real_tables(market, session_factory):
    async with session_factory() as session:
        source = DatabaseJobMarketSource(session)
        stats = await source.stats(job_title="后端", city="上海")
        requirements = await source.requirements(job_title="后端", city="上海", limit=3)

    assert stats.sample_size == 1
    assert stats.salary_min == 20000
    assert stats.salary_p50 == 27500
    assert stats.salary_max == 35000
    assert stats.source_coverage == 1.0
    assert stats.updated_at
    assert {item.skill for item in stats.top_skills} == {"Python", "SQL"}
    assert requirements and requirements[0].ref == "job-001"
    assert requirements[0].company_name == "星海科技"
    assert requirements[0].snippet == "熟悉 Python 与 SQL。"
    assert {item.skill for item in requirements[0].required_skills} == {"Python", "SQL"}


async def test_report_uses_byok_llm_and_records_usage(
    client, market, user_factory, monkeypatch, session_factory
):
    monkeypatch.setattr(settings, "report_require_education", False)
    monkeypatch.setattr(settings, "report_require_project", False)
    _fake_probe(monkeypatch)
    me = await user_factory(phone="13900000081")
    saved = await _save_deepseek_config(client, me["headers"])
    assert saved.status_code == 200, saved.text
    fake = _fake_model(monkeypatch, [VALID_REPORT])

    created = await client.post(
        f"{API}/reports",
        json={"target_job_id": "job-001", "focus": ["SKILL_GAP"]},
        headers={**me["headers"], "Idempotency-Key": "ai-report-0001"},
    )
    assert created.status_code == 202, created.text
    report_id = created.json()["data"]["report_id"]

    detail = await client.get(f"{API}/reports/{report_id}", headers=me["headers"])
    report = detail.json()["data"]["report"]
    assert report["content"]["summary"] == "BYOK 生成的测试报告"
    assert report["content"]["ai_trace"]["source_tier"] == "llm"
    assert report["generator"]["source"] == "实时模型"
    # 数字以系统事实为准：fake 的 2000 被真实中位数覆盖
    assert report["content"]["salary_insight"]["p50"] == 27500
    assert report["model"].startswith("fake:")
    assert fake.call_count == 1

    usage = await client.get(AI_CONFIG, headers=me["headers"])
    assert usage.json()["data"]["usage"]["call_count"] == 1
    assert usage.json()["data"]["usage"]["daily_calls"] == 1

    async with session_factory() as session:
        row = await session.scalar(
            select(UserAIConfig).where(UserAIConfig.user_id == me["id"])
        )
        assert row is not None
        assert row.token_count > 0


async def test_report_degrades_readably_when_model_output_is_invalid(
    client, market, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "report_require_education", False)
    monkeypatch.setattr(settings, "report_require_project", False)
    _fake_probe(monkeypatch)
    me = await user_factory(phone="13900000082")
    await _save_deepseek_config(client, me["headers"])
    _fake_model(monkeypatch, ["这不是 JSON"])

    created = await client.post(
        f"{API}/reports",
        json={"target_job_id": "job-001"},
        headers={**me["headers"], "Idempotency-Key": "ai-report-0002"},
    )
    assert created.status_code == 202, created.text
    detail = await client.get(
        f"{API}/reports/{created.json()['data']['report_id']}", headers=me["headers"]
    )
    report = detail.json()["data"]["report"]
    # 保留规则正文，不把异常栈透给前端
    assert "面向「" in report["content"]["summary"]
    trace = report["content"]["ai_trace"]
    assert trace["source_tier"] == "template"
    assert trace["degraded"] is True
    assert trace["degrade_reason"] == "output_validation_failed"
    assert trace["degrade_reason_text"] == "模型输出格式校验失败，已使用规则模板"
    assert report["generator"]["source"] == "规则模板"


async def test_no_byok_keeps_rule_based_output(
    client, market, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "report_require_education", False)
    monkeypatch.setattr(settings, "report_require_project", False)
    me = await user_factory(phone="13900000083")

    created = await client.post(
        f"{API}/reports",
        json={"target_job_id": "job-001"},
        headers={**me["headers"], "Idempotency-Key": "ai-report-0003"},
    )
    assert created.status_code == 202, created.text
    report = (
        await client.get(
            f"{API}/reports/{created.json()['data']['report_id']}", headers=me["headers"]
        )
    ).json()["data"]["report"]
    trace = report["content"]["ai_trace"]
    assert trace["source_tier"] == "rule"
    assert trace["degrade_reason"] == "no_user_model_config"
    assert trace["degrade_reason_text"] == "未配置自有模型，已使用规则模板"
    assert report["generator"]["source"] == "规则模板"


async def test_decryption_failure_is_readable_and_generation_degrades(
    client, market, user_factory, monkeypatch
):
    monkeypatch.setattr(settings, "report_require_education", False)
    monkeypatch.setattr(settings, "report_require_project", False)
    _fake_probe(monkeypatch)
    me = await user_factory(phone="13900000084")
    await _save_deepseek_config(client, me["headers"])

    # 模拟部署方更换加密密钥：已保存密文无法解密
    monkeypatch.setattr(settings, "ai_config_encryption_key", "rotated-secret")
    fetched = await client.get(AI_CONFIG, headers=me["headers"])
    assert fetched.status_code == 200
    data = fetched.json()["data"]
    assert data["configured"] is True
    assert data["status"] == "INVALID"
    assert "无法解密" in data["message"]
    assert "sk-test-abcd" not in fetched.text

    created = await client.post(
        f"{API}/reports",
        json={"target_job_id": "job-001"},
        headers={**me["headers"], "Idempotency-Key": "ai-report-0004"},
    )
    assert created.status_code == 202, created.text
    report = (
        await client.get(
            f"{API}/reports/{created.json()['data']['report_id']}", headers=me["headers"]
        )
    ).json()["data"]["report"]
    trace = report["content"]["ai_trace"]
    assert trace["degrade_reason"] == "ai_config_decryption_failed"
    assert trace["degrade_reason_text"] == "已保存的密钥无法解密，请重新保存 AI 配置"


async def test_study_plan_uses_byok_llm(
    client, market, user_factory, monkeypatch
):
    _fake_probe(monkeypatch)
    me = await user_factory(phone="13900000085")
    await client.put(
        f"{API}/users/me/skills",
        json={"skills": [{"name": "Python", "level": "INTERMEDIATE"}]},
        headers=me["headers"],
    )
    await _save_deepseek_config(client, me["headers"])
    fake = _fake_model(monkeypatch, [VALID_PLAN])

    response = await client.post(
        f"{API}/study-plans",
        json={"target_job_id": "job-001", "horizon_weeks": 4},
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    plan = response.json()["data"]["plan"]
    assert plan["generated_by"] == "model"
    assert plan["is_placeholder"] is False
    assert plan["ai_trace"]["source_tier"] == "llm"
    assert plan["generator"]["mode"] == "llm"
    assert plan["generator"]["source"] == "实时模型"
    assert plan["tasks"][0]["title"] == "完成 SQL 窗口函数练习"
    assert plan["tasks"][0]["week_index"] == 1
    assert plan["tasks"][0]["skill_code"] == "SK003"
    assert fake.call_count == 1
