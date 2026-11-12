"""学习规划接口：生成、列表、详情、任务状态、归属校验与旧数据兼容。"""

from __future__ import annotations

from types import SimpleNamespace

from httpx import AsyncClient

from ai.schemas import LearningExercise, LearningKnowledgePoint, LearningPlanDraft

API = "/api/v1/study-plans"

SQL_SUMMARY = (
    "SQL 窗口函数在 FROM、WHERE、GROUP BY、HAVING 之后执行，"
    "因此不能在同一层 WHERE 中直接过滤窗口计算结果，需要借助子查询或 CTE。"
    "PARTITION BY 决定分组边界，ORDER BY 决定窗口内排序，"
    "两者共同决定累计、排名与偏移类函数的取值。"
    "使用 ROW_NUMBER、RANK 与 DENSE_RANK 时要明确并列名次的处理差异；"
    "使用 LAG、LEAD 时要确认偏移量与默认值，避免首尾行出现空值。"
    "当查询同时包含聚合与窗口计算时，先用子查询固定粒度，再在外层计算排名，"
    "可以避免重复计数与口径混乱。"
)


def _model_draft() -> LearningPlanDraft:
    return LearningPlanDraft(
        goal="按知识点补齐 SQL 能力",
        knowledge_points=[
            LearningKnowledgePoint(
                title="SQL 窗口函数的执行顺序与边界",
                category="method",
                summary=SQL_SUMMARY,
                key_points=[
                    "窗口函数晚于 WHERE 与 GROUP BY 执行",
                    "PARTITION BY 决定分组边界",
                    "ORDER BY 决定窗口内顺序",
                ],
                exercises=[
                    LearningExercise(
                        question="写出每个部门薪资排名前 3 的查询。",
                        answer="用 ROW_NUMBER() OVER (PARTITION BY dept ORDER BY salary DESC)。",
                        explanation="窗口函数不能直接写在 WHERE 中。",
                        difficulty="basic",
                    ),
                    LearningExercise(
                        question="计算相邻两次下单的间隔天数。",
                        answer=(
                            "使用 LAG(order_date) OVER "
                            "(PARTITION BY user_id ORDER BY order_date)。"
                        ),
                        explanation="首行没有前值，需要明确空值口径。",
                        difficulty="medium",
                    ),
                ],
                source_hint="SQL 窗口函数入门",
            )
        ],
        is_placeholder=False,
    )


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
        json={"target_job_id": "job-001"},
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    plan = response.json()["data"]["plan"]
    assert plan["target_job_id"] == "job-001"
    assert plan["generated_by"] == "template"
    assert plan["is_placeholder"] is True
    assert plan["generator"]["mode"] == "rule-based"
    assert plan["gap_summary"]["gap_count"] >= 1
    assert len(plan["tasks"]) >= 1
    assert plan["progress"]["total"] == len(plan["tasks"])
    assert plan["progress"]["done"] == 0
    assert "horizon_weeks" not in plan

    task = plan["tasks"][0]
    assert task["category"] in {
        "concept",
        "method",
        "calculation",
        "application",
        "common_error",
    }
    assert len(task["summary"]) >= 150
    assert 3 <= len(task["key_points"]) <= 6
    assert len(task["exercises"]) >= 2
    for exercise in task["exercises"]:
        assert exercise["question"]
        assert exercise["answer"]
        assert exercise["explanation"]
        assert exercise["difficulty"] in {"basic", "medium", "hard"}
    assert "estimated_hours" not in task
    assert "week_index" not in task

    listed = await client.get(API, headers=me["headers"])
    assert listed.json()["data"]["items"][0]["generated_by"] == "template"
    assert listed.json()["data"]["items"][0]["is_placeholder"] is True
    assert "horizon_weeks" not in listed.json()["data"]["items"][0]


async def test_template_plan_uses_learning_resource(
    client: AsyncClient, market, user_factory, session_factory
):
    """模板兜底必须从站内学习资源抽取真实知识点，而不是退回阶段 + 小时。"""
    from app.models import LearningResource

    async with session_factory() as session:
        session.add(
            LearningResource(
                slug="sql-window-functions",
                title="SQL 窗口函数入门",
                category="COMPUTER",
                summary="窗口函数用于分组内排名与偏移计算",
                tags=["SQL"],
                difficulty="BEGINNER",
                status="PUBLISHED",
                body_markdown="## 学习路径\n\n**阶段 1：窗口函数执行顺序（3 小时）**\n\n"
                + SQL_SUMMARY
                + "\n\n## 可执行练习\n\n1. 用 ROW_NUMBER 写出每个部门薪资前三的查询。\n"
                "2. 用 LAG 计算同一用户相邻订单的间隔天数。\n",
            )
        )
        await session.commit()

    me = await user_factory(phone="13900000028")
    await client.put(
        "/api/v1/users/me/skills",
        json={"skills": [{"name": "Python", "level": "ADVANCED"}]},
        headers=me["headers"],
    )
    response = await client.post(
        API, json={"target_job_id": "job-001"}, headers=me["headers"]
    )
    assert response.status_code == 201, response.text
    tasks = response.json()["data"]["plan"]["tasks"]
    assert tasks[0]["title"] == "窗口函数执行顺序"
    assert tasks[0]["source_hint"] == "SQL 窗口函数入门"
    assert "小时" not in tasks[0]["title"]
    assert "阶段" not in tasks[0]["title"]
    assert "小时" not in tasks[0]["summary"]


async def test_create_plan_with_model_marks_model(
    client: AsyncClient, market, user_factory, monkeypatch
):
    me = await user_factory(phone="13900000027")
    draft = _model_draft()
    outcome = SimpleNamespace(
        content=draft,
        source_tier="llm",
        model_id="fake-model@v1",
        degraded=False,
        degrade_reason=None,
        cached=True,
        call_log=SimpleNamespace(
            latency_ms=9,
            prompt_version="learning-v0.2",
            error_kind=None,
            injection_flags=[],
        ),
    )

    class _FakePipeline:
        async def generate_learning_plan(self, **kwargs):
            return outcome

    async def _fake_create_pipeline(db, user_id):
        return _FakePipeline(), None

    monkeypatch.setattr(
        "app.services.study_plan.ai_generation.create_pipeline",
        _fake_create_pipeline,
    )

    response = await client.post(
        API,
        json={"target_job_id": "job-001"},
        headers=me["headers"],
    )
    assert response.status_code == 201, response.text
    plan = response.json()["data"]["plan"]
    assert plan["generated_by"] == "model"
    assert plan["is_placeholder"] is False
    assert plan["generator"]["mode"] == "llm"
    assert len(plan["tasks"]) == 1
    task = plan["tasks"][0]
    assert task["summary"] == SQL_SUMMARY
    assert task["source_hint"] == "SQL 窗口函数入门"
    assert task["exercises"][0]["difficulty"] == "basic"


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


async def test_legacy_task_data_is_renderable(
    client: AsyncClient, market, user_factory, session_factory
):
    """旧数据只有 description + estimated_hours 时，接口仍返回可渲染结构。"""
    from app.models import StudyPlan, StudyPlanTask

    me = await user_factory(phone="13900000029")
    async with session_factory() as session:
        plan = StudyPlan(
            user_id=me["id"],
            title="旧版学习计划",
            target_job_title="前端开发工程师",
            horizon_weeks=4,
            status="ACTIVE",
            generated_by="rule-based",
        )
        session.add(plan)
        await session.flush()
        session.add(
            StudyPlanTask(
                plan_id=plan.id,
                week_index=1,
                sort_order=0,
                title="阶段 1：HTML 基础",
                description="旧版段落描述，没有知识点总结字段。",
                estimated_hours=6,
                status="TODO",
                priority="HIGH",
            )
        )
        await session.commit()
        plan_id = plan.id

    detail = await client.get(f"{API}/{plan_id}", headers=me["headers"])
    assert detail.status_code == 200, detail.text
    task = detail.json()["data"]["plan"]["tasks"][0]
    # 旧数据的“阶段 N / 时长”前缀在读取时被清洗，并标记为待重建
    assert task["title"] == "HTML 基础"
    assert task["summary"] == "旧版段落描述，没有知识点总结字段。"
    assert task["category"] == "concept"
    assert task["key_points"] == []
    assert task["exercises"] == []
    assert task["needs_rebuild"] is True
    assert "week_index" not in task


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
