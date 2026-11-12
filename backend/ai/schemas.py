"""输出契约与输入事实模型。

原则：
- 两套输出都使用严格 JSON Schema（`extra="forbid"`），校验失败直接降级；
- 数字类结论（薪资、匹配分）由系统事实回填，模型只负责叙述；
- 画像输入模型不包含姓名、手机号、邮箱等字段，从结构上阻止 PII 进入提示词。
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .content_rules import find_forbidden_phrases, is_vague_only

Level = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
Priority = Literal["HIGH", "MEDIUM", "LOW"]
ResourceType = Literal["COURSE", "DOC", "PROJECT", "BOOK", "COMMUNITY", "OTHER"]
CostLevel = Literal["FREE", "LOW", "MEDIUM", "HIGH"]
CitationSource = Literal["job_market", "job_posting", "profile", "resource", "retrieval", "rule"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------------------
# 输入事实（由适配层提供，不属于模型输出）
# ---------------------------------------------------------------------------
class SkillHolding(StrictModel):
    name: str = Field(min_length=1, max_length=64)
    level: Level = "INTERMEDIATE"


class ProfileFacts(StrictModel):
    """仅保留可用于生成的最小画像；姓名/联系方式不得进入此模型。"""

    major: str | None = Field(default=None, max_length=64)
    degree: str | None = Field(default=None, max_length=16)
    city: str | None = Field(default=None, max_length=32)
    graduation_year: int | None = Field(default=None, ge=1900, le=2100)
    completeness: int = Field(default=0, ge=0, le=100)
    skills: list[SkillHolding] = Field(default_factory=list, max_length=30)
    project_highlights: list[str] = Field(default_factory=list, max_length=5)
    target_job_titles: list[str] = Field(default_factory=list, max_length=5)


class SkillDemand(StrictModel):
    """来自“岗位统计 + 技能要求”抽象层的一条技能需求。"""

    skill: str = Field(min_length=1, max_length=64)
    required_level: Level = "INTERMEDIATE"
    demand_share: float = Field(default=0.0, ge=0.0, le=1.0)
    sample_size: int = Field(default=0, ge=0)


class ResourceFacts(StrictModel):
    """学习资源事实；未提供的资源不允许模型自行补充。"""

    title: str = Field(min_length=1, max_length=120)
    resource_type: ResourceType = "OTHER"
    url: str | None = Field(default=None, max_length=512)
    cost_level: CostLevel = "FREE"
    skills: list[str] = Field(default_factory=list, max_length=5)


# ---------------------------------------------------------------------------
# 求职报告输出
# ---------------------------------------------------------------------------
class DimensionScore(StrictModel):
    name: str = Field(min_length=1, max_length=20)
    score: int = Field(ge=0, le=100)
    comment: str = Field(min_length=1, max_length=200)


class ModerationVerdict(StrictModel):
    """社区内容审核结论：allow / flag / block。"""

    decision: Literal["allow", "flag", "block"]
    reason_code: str = Field(default="OK", max_length=32)
    reason: str = Field(default="", max_length=200)
    categories: list[str] = Field(default_factory=list, max_length=6)


class SkillGap(StrictModel):
    skill_name: str = Field(min_length=1, max_length=64)
    required_level: Level
    user_level: Level | None = None
    priority: Priority = "MEDIUM"


class ActionPhase(StrictModel):
    phase: str = Field(min_length=1, max_length=32)
    actions: list[str] = Field(min_length=1, max_length=5)


class SalaryInsight(StrictModel):
    city: str | None = Field(default=None, max_length=32)
    min: int | None = Field(default=None, ge=0)
    p50: int | None = Field(default=None, ge=0)
    max: int | None = Field(default=None, ge=0)
    sample_size: int = Field(default=0, ge=0)
    is_estimated: bool = False


class Citation(StrictModel):
    source: CitationSource
    ref: str = Field(min_length=1, max_length=128)
    snippet: str | None = Field(default=None, max_length=300)


class ReportDraft(StrictModel):
    schema_version: Literal["v1"] = "v1"
    summary: str = Field(min_length=1, max_length=400)
    match_score: int = Field(ge=0, le=100)
    dimensions: list[DimensionScore] = Field(min_length=1, max_length=5)
    skill_gaps: list[SkillGap] = Field(default_factory=list, max_length=8)
    action_plan: list[ActionPhase] = Field(min_length=1, max_length=4)
    salary_insight: SalaryInsight
    risk_notes: list[str] = Field(default_factory=list, max_length=5)
    citations: list[Citation] = Field(default_factory=list, max_length=8)
    is_placeholder: bool = False
    generated_by: Literal["llm", "template", "precomputed"] = "llm"


# ---------------------------------------------------------------------------
# 学习规划输出（v2：按知识点组织，不再输出时长 / 周数 / 阶段）
# ---------------------------------------------------------------------------
KnowledgePointCategory = Literal[
    "concept", "method", "calculation", "application", "common_error"
]
ExerciseDifficulty = Literal["basic", "medium", "hard"]

# 知识点总结的“空话”黑名单：提示词与模板兜底都不得命中
FILLER_PHRASES = ("了解", "熟悉", "掌握")
# 单条要点的长度上限：防止模型把整段正文塞进一条要点
KEY_POINT_MAX_CHARS = 120
KeyPointText = Annotated[str, Field(min_length=1, max_length=KEY_POINT_MAX_CHARS)]


class LearningExercise(StrictModel):
    """知识点配套练习：题干 + 参考答案 + 解析。"""

    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=1200)
    explanation: str = Field(min_length=1, max_length=1200)
    difficulty: ExerciseDifficulty = "basic"


class LearningKnowledgePoint(StrictModel):
    """一个可学习、可练习的知识点。"""

    title: str = Field(min_length=1, max_length=120)
    category: KnowledgePointCategory = "concept"
    # 至少 150 字，要讲清定义、适用条件与关键结论
    summary: str = Field(min_length=150, max_length=1500)
    key_points: list[KeyPointText] = Field(min_length=3, max_length=6)
    exercises: list[LearningExercise] = Field(min_length=2, max_length=5)
    source_hint: str | None = Field(default=None, max_length=160)

    @field_validator("summary")
    @classmethod
    def _reject_vague_summary(cls, value: str) -> str:
        """总结必须是可验证的具体内容，不得出现阶段/时长或整句空话。"""
        if is_vague_only(value):
            raise ValueError("summary 不得用「了解 / 熟悉 / 掌握 + 名词」的空话交差")
        phrases = find_forbidden_phrases(value)
        if phrases:
            raise ValueError(f"summary 不得包含阶段/时长表述：{'、'.join(phrases)}")
        return value

    @field_validator("key_points")
    @classmethod
    def _reject_vague_key_points(cls, value: list[str]) -> list[str]:
        """每条要点都要有具体内容，不能是「掌握 xx」式罗列。"""
        for item in value:
            if is_vague_only(item):
                raise ValueError(f"要点不得是空话：{item[:40]}")
            phrases = find_forbidden_phrases(item)
            if phrases:
                raise ValueError(f"要点不得包含阶段/时长表述：{'、'.join(phrases)}")
        return value

    @field_validator("exercises")
    @classmethod
    def _reject_duration_in_exercises(cls, value: list[LearningExercise]) -> list[LearningExercise]:
        for exercise in value:
            for text in (exercise.question, exercise.answer, exercise.explanation):
                phrases = find_forbidden_phrases(text)
                if phrases:
                    raise ValueError(
                        f"练习题不得包含阶段/时长表述：{'、'.join(phrases)}"
                    )
        return value


class LearningResource(StrictModel):
    title: str = Field(min_length=1, max_length=120)
    resource_type: ResourceType = "OTHER"
    url: str | None = Field(default=None, max_length=512)
    cost_level: CostLevel = "FREE"


class LearningPlanDraft(StrictModel):
    schema_version: Literal["v2"] = "v2"
    goal: str = Field(min_length=1, max_length=200)
    knowledge_points: list[LearningKnowledgePoint] = Field(
        min_length=1, max_length=10
    )
    resources: list[LearningResource] = Field(default_factory=list, max_length=8)
    citations: list[Citation] = Field(default_factory=list, max_length=8)
    is_placeholder: bool = False
    generated_by: Literal["llm", "template", "precomputed"] = "llm"


__all__ = [
    "ActionPhase",
    "Citation",
    "DimensionScore",
    "FILLER_PHRASES",
    "KnowledgePointCategory",
    "LearningExercise",
    "LearningKnowledgePoint",
    "LearningPlanDraft",
    "LearningResource",
    "ModerationVerdict",
    "ProfileFacts",
    "ReportDraft",
    "ResourceFacts",
    "SalaryInsight",
    "SkillDemand",
    "SkillGap",
    "SkillHolding",
]
