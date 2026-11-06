"""测试辅助：注册登录与最小岗位市场种子数据。"""

from __future__ import annotations

from typing import Any

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Company,
    DimIndustry,
    DimMajor,
    DimSkill,
    Job,
    JobMajor,
    JobMarketStat,
    JobSkill,
)
from app.utils.context import utcnow

PASSWORD = "passw0rd123"
INVITE_CODE = "test-invite-2026"
API = "/api/v1"


async def register_user(
    client: AsyncClient,
    *,
    phone: str = "13900000001",
    nickname: str = "测试用户",
) -> dict[str, Any]:
    """走完整注册流程，返回 user_id / Bearer 头 / 用户对象。"""
    code_response = await client.post(
        f"{API}/auth/verification-codes", json={"phone": phone, "scene": "REGISTER"}
    )
    assert code_response.status_code == 200, code_response.text
    code = code_response.json()["data"]["debug_code"]

    response = await client.post(
        f"{API}/auth/register",
        json={
            "phone": phone,
            "code": code,
            "password": PASSWORD,
            "nickname": nickname,
            "invite_code": INVITE_CODE,
            "agree_terms": True,
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    return {
        "id": data["user"]["id"],
        "phone": phone,
        "user": data["user"],
        "token": data["tokens"]["access_token"],
        "headers": {"Authorization": f"Bearer {data['tokens']['access_token']}"},
    }


async def seed_market(session: AsyncSession) -> dict[str, Any]:
    """字典 + 两家公司 + 三个岗位，覆盖城市/技能/学历/关键词筛选。"""
    session.add_all(
        [
            DimIndustry(code="INT001", name="互联网"),
            DimIndustry(code="INT002", name="金融"),
            DimSkill(code="SK001", name="Python", category="技术"),
            DimSkill(code="SK002", name="Java", category="技术"),
            DimSkill(code="SK003", name="SQL", category="数据"),
            DimMajor(code="MJ001", name="计算机科学与技术"),
            DimMajor(code="MJ002", name="软件工程"),
        ]
    )
    await session.flush()

    company_a = Company(
        id="company-001", name="星海科技", industry_code="INT001", city="上海"
    )
    company_b = Company(
        id="company-002", name="远航数据", industry_code="INT002", city="北京"
    )
    session.add_all([company_a, company_b])
    await session.flush()

    now = utcnow()
    job_a = Job(
        id="job-001",
        company_id=company_a.id,
        company_name=company_a.name,
        title="后端开发工程师",
        industry_code="INT001",
        city="上海",
        salary_min=20000,
        salary_max=35000,
        education_required="BACHELOR",
        headcount=3,
        hired_count=1,
        description="负责服务端接口与数据层。",
        requirements="熟悉 Python 与 SQL。",
        source="test-seed",
        status="PUBLISHED",
        dedup_hash="test-job-001",
        published_at=now,
    )
    job_b = Job(
        id="job-002",
        company_id=company_b.id,
        company_name=company_b.name,
        title="前端开发工程师",
        industry_code="INT002",
        city="北京",
        salary_min=18000,
        salary_max=30000,
        education_required="MASTER",
        headcount=2,
        hired_count=0,
        description="负责数据看板前端。",
        requirements="熟悉 Java 与前端框架。",
        source="test-seed",
        status="PUBLISHED",
        dedup_hash="test-job-002",
        published_at=now,
    )
    job_c = Job(
        id="job-003",
        company_id=company_a.id,
        company_name=company_a.name,
        title="数据分析师",
        industry_code="INT001",
        city="上海",
        salary_min=15000,
        salary_max=25000,
        education_required="UNLIMITED",
        headcount=2,
        hired_count=0,
        description="负责业务数据分析。",
        requirements="熟悉 SQL。",
        source="test-seed",
        status="PUBLISHED",
        dedup_hash="test-job-003",
        published_at=now,
    )
    session.add_all([job_a, job_b, job_c])
    await session.flush()

    session.add_all(
        [
            JobSkill(job_id=job_a.id, skill_code="SK001", required_level="ADVANCED"),
            JobSkill(job_id=job_a.id, skill_code="SK003", required_level="INTERMEDIATE"),
            JobSkill(job_id=job_b.id, skill_code="SK002", required_level="INTERMEDIATE"),
            JobSkill(job_id=job_c.id, skill_code="SK003", required_level="ADVANCED"),
            JobMajor(job_id=job_a.id, major_code="MJ001", weight=100),
            JobMajor(job_id=job_b.id, major_code="MJ002", weight=100),
            JobMarketStat(
                stat_date=now.date(),
                dimension="CITY",
                dimension_value="上海",
                city="上海",
                industry_code="INT001",
                education_required="",
                job_count=2,
                sample_size=120,
                avg_salary_min=18000,
                avg_salary_max=32000,
                median_salary=26000,
                top_skills=[{"name": "Python", "count": 40}],
                source="test-dataset@v1",
                collected_at=now,
            ),
            JobMarketStat(
                stat_date=now.date(),
                dimension="CITY",
                dimension_value="北京",
                city="北京",
                industry_code="INT002",
                education_required="MASTER",
                job_count=1,
                sample_size=30,
                avg_salary_min=18000,
                avg_salary_max=30000,
                median_salary=24000,
                top_skills=[{"name": "Java", "count": 12}],
                source="test-dataset@v1",
                collected_at=now,
            ),
            JobMarketStat(
                stat_date=now.date(),
                dimension="JOB_TYPE",
                dimension_value="技术研发",
                job_count=2,
                sample_size=2,
                source="test-dataset@v1",
                collected_at=now,
            ),
            JobMarketStat(
                stat_date=now.date(),
                dimension="IDENTITY",
                dimension_value="应届",
                job_count=3,
                sample_size=3,
                source="test-dataset@v1",
                collected_at=now,
            ),
            JobMarketStat(
                stat_date=now.date(),
                dimension="SKILL",
                dimension_value="Python",
                job_count=2,
                sample_size=2,
                source="test-dataset@v1",
                collected_at=now,
            ),
        ]
    )
    await session.flush()
    return {
        "company_id": company_a.id,
        "job_id": job_a.id,
        "job_ids": [job_a.id, job_b.id, job_c.id],
    }
