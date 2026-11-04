"""比赛/离线演示使用的固定输入，与 `precomputed/` 中的样例一一对应。"""

from __future__ import annotations

from .schemas import ProfileFacts, ResourceFacts, SkillDemand, SkillHolding
from .sources.job_market import InMemoryJobMarketSource, JobMarketStats, JobRequirement

DEMO_PROFILE = ProfileFacts(
    major="金融学",
    degree="本科",
    city="上海",
    graduation_year=2027,
    completeness=78,
    skills=[
        SkillHolding(name="SQL", level="ADVANCED"),
        SkillHolding(name="Python", level="ADVANCED"),
        SkillHolding(name="AB实验", level="INTERMEDIATE"),
        SkillHolding(name="Excel", level="ADVANCED"),
    ],
    project_highlights=[
        "用 Python 清洗某券商行业底稿，处理约 2 万条数据",
        "搭建 AB 实验看板，定位转化率下降原因",
    ],
    target_job_titles=["券商研究所数据分析实习生", "互联网数据分析师"],
)

DEMO_STATS = JobMarketStats(
    job_title="券商研究所数据分析实习生",
    city="上海",
    sample_size=24,
    salary_min=6000,
    salary_p50=8500,
    salary_max=12000,
    top_skills=[
        SkillDemand(
            skill="SQL", required_level="ADVANCED", demand_share=0.88, sample_size=21
        ),
        SkillDemand(
            skill="Python", required_level="INTERMEDIATE", demand_share=0.79, sample_size=19
        ),
        SkillDemand(
            skill="AB实验", required_level="INTERMEDIATE", demand_share=0.54, sample_size=13
        ),
        SkillDemand(
            skill="Wind", required_level="INTERMEDIATE", demand_share=0.46, sample_size=11
        ),
        SkillDemand(
            skill="财报口径", required_level="BEGINNER", demand_share=0.38, sample_size=9
        ),
    ],
    education_distribution={"本科": 18, "硕士": 6},
    source_coverage=0.75,
    updated_at="2026-10-31",
)

DEMO_REQUIREMENTS = [
    JobRequirement(
        ref="req-001",
        title="券商研究所数据分析实习生",
        company_name="国泰君安证券",
        city="上海",
        education_required="本科",
        required_skills=[
            SkillDemand(skill="SQL", required_level="ADVANCED"),
            SkillDemand(skill="Python", required_level="INTERMEDIATE"),
            SkillDemand(skill="Wind", required_level="INTERMEDIATE"),
        ],
        snippet=(
            "负责行业数据库维护与底稿更新，熟练使用 Wind、Excel，"
            "理解财报口径；有 AB 实验经验优先。"
        ),
    ),
    JobRequirement(
        ref="req-002",
        title="互联网数据分析师",
        company_name="某互联网公司",
        city="上海",
        education_required="本科",
        required_skills=[
            SkillDemand(skill="SQL", required_level="ADVANCED"),
            SkillDemand(skill="AB实验", required_level="INTERMEDIATE"),
            SkillDemand(skill="数据可视化", required_level="INTERMEDIATE"),
        ],
        snippet="负责业务指标监控与 AB 实验分析，要求 SQL 熟练、能独立完成归因。",
    ),
]

DEMO_RESOURCES = [
    ResourceFacts(
        title="Wind 金融终端数据提取入门（校内数据库培训）",
        resource_type="COURSE",
        cost_level="FREE",
        skills=["Wind"],
    ),
    ResourceFacts(
        title="财报分析：三张表与关键比率",
        resource_type="DOC",
        cost_level="FREE",
        skills=["财报口径"],
    ),
]


def build_demo_source() -> InMemoryJobMarketSource:
    return InMemoryJobMarketSource([DEMO_STATS], DEMO_REQUIREMENTS)
