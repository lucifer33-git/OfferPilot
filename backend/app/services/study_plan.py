"""学习规划服务：按知识点组织（技能差距 → 知识点 + 总结 + 练习）。

AI 挂载：用户配置 BYOK 时走 `backend/ai/` 的 L2 真实调用；
未配置 / 调用失败时使用模板兜底，模板从站内学习资源抽取真实知识点，
不再输出时长、周数或“阶段”划分，并在 `ai_trace` 记录可读降级原因。

兼容口径：
- `study_plan_tasks` 的历史字段 `estimated_hours` / `week_index` 保留在库内，
  新任务固定写 0 / 1，不再对外输出；
- 旧记录没有 `summary` / `key_points` / `exercises` 时，用 `description` 兜底。
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.content_rules import check_learning_point, find_forbidden_phrases, is_vague_only
from ai.schemas import ResourceFacts, SkillGap
from app.core.config import settings
from app.core.errors import ApiError
from app.db import session as db_session
from app.learning.taxonomy import normalize_tag
from app.models import (
    CATEGORY_COMPUTER,
    KNOWLEDGE_POINT_CATEGORIES,
    DimSkill,
    Job,
    JobSkill,
    LearningDemandFeedback,
    LearningResource,
    StudyPlan,
    StudyPlanTask,
    User,
    UserSkill,
)
from app.schemas.study_plan import StudyPlanCreate
from app.services import ai_generation, job_profiles
from app.services import profile as profile_service
from app.services.quota import consume_quota
from app.utils.context import iso_now, utcnow

logger = logging.getLogger("app.study_plan")

LEVEL_RANK = {"BEGINNER": 1, "INTERMEDIATE": 2, "ADVANCED": 3}
LEVEL_NAME = {1: "BEGINNER", 2: "INTERMEDIATE", 3: "ADVANCED"}
PRIORITY_BY_GAP = {3: "HIGH", 2: "MEDIUM", 1: "LOW"}
LEVEL_TEXT = {"BEGINNER": "入门", "INTERMEDIATE": "进阶", "ADVANCED": "高阶"}

# 后台生成状态：GENERATING 期间同一用户只允许一个任务，避免重复消耗 token
PLAN_GENERATING = "GENERATING"
PLAN_ACTIVE = "ACTIVE"
PLAN_FAILED = "FAILED"
GENERATION_STAGE_LABELS = {
    "queued": "正在准备画像与技能差距",
    "generating": "正在生成知识点与练习",
    "validating": "正在校验内容并保存",
    "done": "已完成",
    "failed": "生成失败",
}
# 生成中的互斥锁按事件循环隔离，兼容测试里的多事件循环
_admission_locks: dict[int, asyncio.Lock] = {}


def _admission_lock() -> asyncio.Lock:
    loop_id = id(asyncio.get_running_loop())
    return _admission_locks.setdefault(loop_id, asyncio.Lock())


# 单份计划最多展示的知识点数量，与历史任务上限保持一致
MAX_KNOWLEDGE_POINTS = 6
# 单篇学习资源最多抽取的知识点数量，避免一份计划被同一篇资料占满
MAX_POINTS_PER_RESOURCE = 3
# 知识点总结最小长度：与 ai/schemas.py 的约束保持一致
MIN_SUMMARY_CHARS = 150
# 空话替换：模板兜底也必须输出可验证描述
FILLER_REPLACEMENTS = (("了解", "理解"), ("熟悉", "能熟练调用"), ("掌握", "能实际运用"))
# 资源正文里不属于知识点的通用标题
GENERIC_SECTION_TITLES = {
    "这篇解决什么问题",
    "前置知识",
    "参考链接",
    "参考资料",
    "可执行练习",
    "常见误区",
    "分阶段学习路径",
    "学习路径",
    "总结",
}

_BOLD_HEADING = re.compile(r"^\*\*(.+?)\*\*\s*$")
_MD_HEADING = re.compile(r"^#{2,3}\s+(.+?)\s*$")
_STAGE_PREFIX = re.compile(r"^阶段\s*[0-9一二三四五六七八九十]+\s*[:：]\s*")
_KNOWLEDGE_PREFIX = re.compile(r"^知识点\s*[0-9一二三四五六七八九十]+\s*[:：]\s*")
_DURATION_SUFFIX = re.compile(r"[（(][^）)]*(?:小时|分钟|天|周|月)[^）)]*[）)]\s*$")
_LIST_PREFIX = re.compile(r"^(?:[-*+]|\d+[.、])\s*")


def sanitize_legacy_text(value: str) -> str:
    """只清理旧数据里的“阶段 N / X 小时”痕迹，保留 Markdown 结构。"""
    text = str(value or "").strip()
    if not text:
        return ""
    text = _STAGE_PREFIX.sub("", text)
    text = _KNOWLEDGE_PREFIX.sub("", text)
    for phrase in find_forbidden_phrases(text):
        text = text.replace(phrase, "")
    text = re.sub(r"[（(]\s*[）)]", "", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def _task_dict(item: StudyPlanTask) -> dict:
    """对外任务结构：知识点字段 + 状态；旧数据用 description 兜底。"""
    summary = sanitize_legacy_text(item.summary or item.description or "")
    key_points = [sanitize_legacy_text(point) for point in (item.key_points or [])]
    key_points = [point for point in key_points if point]
    category = item.category if item.category in KNOWLEDGE_POINT_CATEGORIES else "concept"
    return {
        "id": item.id,
        "sort_order": item.sort_order,
        "title": sanitize_legacy_text(item.title) or item.title,
        "category": category,
        "summary": summary,
        "key_points": key_points,
        "exercises": item.exercises or [],
        "source_hint": item.source_hint,
        "skill_name": item.skill_name,
        "priority": item.priority,
        "status": item.status,
        # 旧数据没有知识点结构：前端提示重新生成，而不是继续显示笼统描述
        "needs_rebuild": not key_points,
        "completed_at": iso_now(item.completed_at) if item.completed_at else None,
        "created_at": iso_now(item.created_at),
        "updated_at": iso_now(item.updated_at),
    }


def _generation_flags(plan: StudyPlan) -> tuple[str, bool]:
    """对外统一标识：`generated_by` 只取 `model` / `template`。

    库内 `plan.generated_by` 仍保留 `llm` / `rule-based` 等内部值，
    统一值用于前端判断是否需要展示“模板生成”提示。
    """
    is_model = plan.generated_by in {"llm", "precomputed"}
    return ("model" if is_model else "template"), not is_model


def _generation_meta(plan: StudyPlan) -> dict:
    return dict((plan.ai_trace or {}).get("generation") or {})


def _generation_info(plan: StudyPlan) -> dict | None:
    """生成中/失败时返回进度信息；已完成计划不额外占字段。"""
    if plan.status not in {PLAN_GENERATING, PLAN_FAILED}:
        return None
    meta = _generation_meta(plan)
    started_ts = meta.get("started_ts")
    elapsed = None
    started_at = None
    if isinstance(started_ts, (int, float)) and started_ts > 0:
        elapsed = max(0, int(time.time() - float(started_ts)))
        started_at = iso_now(datetime.fromtimestamp(float(started_ts), UTC))
    stage = str(
        meta.get("stage") or ("generating" if plan.status == PLAN_GENERATING else "failed")
    )
    return {
        "stage": stage,
        "stage_label": GENERATION_STAGE_LABELS.get(stage, "正在生成"),
        "started_at": started_at,
        "elapsed_seconds": elapsed,
        "retryable": plan.status == PLAN_FAILED,
        "error_code": meta.get("error_code"),
        "error_text": meta.get("error_text"),
    }


def _is_generation_stale(plan: StudyPlan) -> bool:
    started_ts = _generation_meta(plan).get("started_ts")
    if not isinstance(started_ts, (int, float)) or started_ts <= 0:
        return True
    return time.time() - float(started_ts) > settings.study_plan_generation_timeout_seconds


def _mark_generation_failed(
    plan: StudyPlan, *, code: str, text: str, retryable: bool = True
) -> None:
    trace = dict(plan.ai_trace or {})
    meta = dict(trace.get("generation") or {})
    meta.update(
        {
            "stage": "failed",
            "finished_ts": time.time(),
            "error_code": code,
            "error_text": text,
            "retryable": retryable,
        }
    )
    trace["generation"] = meta
    plan.ai_trace = trace
    plan.status = PLAN_FAILED


def _plan_dict(plan: StudyPlan, tasks: list[StudyPlanTask]) -> dict:
    done = sum(1 for item in tasks if item.status == "DONE")
    total = len(tasks)
    generated_by, is_placeholder = _generation_flags(plan)
    return {
        "id": plan.id,
        "title": plan.title,
        "target_job_id": plan.target_job_id,
        "target_job_title": plan.target_job_title,
        "status": plan.status,
        # 生成中/失败时提供阶段、已用时间与重试标记，前端据此区分三种状态
        "generation": _generation_info(plan),
        "generated_by": generated_by,
        "is_placeholder": is_placeholder,
        "generator": {
            "mode": plan.generated_by,
            "source": "实时模型"
            if plan.generated_by in {"llm", "precomputed"}
            else "规则模板",
            "degraded": bool((plan.ai_trace or {}).get("degraded")),
            "degrade_reason": (plan.ai_trace or {}).get("degrade_reason_text"),
        },
        "gap_summary": plan.gap_summary or {},
        "ai_trace": plan.ai_trace,
        "progress": {
            "total": total,
            "done": done,
            "percent": round(done / total * 100) if total else 0,
        },
        "tasks": [_task_dict(item) for item in tasks],
        "created_at": iso_now(plan.created_at),
        "updated_at": iso_now(plan.updated_at),
    }


def _summary_dict(plan: StudyPlan, done: int, total: int) -> dict:
    generated_by, is_placeholder = _generation_flags(plan)
    return {
        "id": plan.id,
        "title": plan.title,
        "target_job_title": plan.target_job_title,
        "status": plan.status,
        "generation": _generation_info(plan),
        "generated_by": generated_by,
        "is_placeholder": is_placeholder,
        "progress_percent": round(done / total * 100) if total else 0,
        "created_at": iso_now(plan.created_at),
    }


async def _target_job(
    db: AsyncSession,
    payload: StudyPlanCreate,
    fallback_titles: list[str],
) -> Job | None:
    if payload.target_job_id:
        job = await db.scalar(
            select(Job).where(
                Job.id == payload.target_job_id, Job.status == "PUBLISHED"
            )
        )
        if job is None:
            raise ApiError(40001)
        return job

    titles = [payload.target_job_title] if payload.target_job_title else fallback_titles
    for title in titles:
        job = await db.scalar(
            select(Job)
            .where(Job.status == "PUBLISHED", Job.title.ilike(f"%{title}%"))
            .order_by(Job.published_at.desc())
            .limit(1)
        )
        if job is not None:
            return job
    return None


async def _job_skills(db: AsyncSession, job_id: str) -> list[dict]:
    rows = await db.execute(
        select(JobSkill.skill_code, DimSkill.name, JobSkill.required_level)
        .join(DimSkill, DimSkill.code == JobSkill.skill_code)
        .where(JobSkill.job_id == job_id)
    )
    return [
        {"code": code, "name": name, "required_level": level}
        for code, name, level in rows
    ]


async def _user_skill_map(db: AsyncSession, user_id: str) -> dict[str, int]:
    rows = (
        await db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    result: dict[str, int] = {}
    for row in rows:
        rank = LEVEL_RANK.get(row.level, 0)
        if row.skill_code:
            result[f"code:{row.skill_code}"] = rank
        result[f"name:{normalize_tag(row.skill_name)}"] = rank
    return result


def _skill_gaps(job_skills: list[dict], user_skills: dict[str, int]) -> tuple[list[dict], int]:
    gaps: list[dict] = []
    matched = 0
    for skill in job_skills:
        name = normalize_tag(skill["name"])
        user_rank = user_skills.get(f"name:{name}", 0)
        if skill.get("code"):
            user_rank = max(user_rank, user_skills.get(f"code:{skill['code']}", 0))
        required = LEVEL_RANK.get(skill["required_level"], 2)
        if user_rank >= required:
            matched += 1
            continue
        gaps.append(
            {
                "skill_code": skill["code"],
                "skill_name": name,
                "required_level": skill["required_level"],
                "user_level": LEVEL_NAME.get(user_rank),
                "priority": PRIORITY_BY_GAP.get(required - user_rank, "MEDIUM"),
            }
        )
    gaps.sort(key=lambda item: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}[item["priority"]])
    return gaps, matched


def _merge_role_skills(
    job_skills: list[dict], role_skills: list[str] | None
) -> list[dict]:
    """岗位技能与角色通用技能合并：同名以岗位级 required_level / code 为准。"""
    merged: list[dict] = []
    seen: set[str] = set()
    for skill in job_skills:
        name = normalize_tag(skill["name"])
        key = name.casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append({**skill, "name": name})
    for raw in role_skills or []:
        name = normalize_tag(raw)
        key = name.casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append(
            {"code": None, "name": name, "required_level": "INTERMEDIATE"}
        )
    return merged


# ---------------------------------------------------------------------------
# 模板兜底：从站内学习资源正文抽取知识点
# ---------------------------------------------------------------------------
def _clean_text(value: str) -> str:
    """清洗 Markdown 噪音并替换空话，保证输出是可读中文。"""
    text = re.sub(r"```.*?```", "", value or "", flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*|__", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    # 旧正文里的“阶段 3 / 16 小时 / 第 2 周”不得进入知识点
    for phrase in find_forbidden_phrases(text):
        text = text.replace(phrase, "")
    for source, target in FILLER_REPLACEMENTS:
        text = text.replace(source, target)
    return re.sub(r"\s+", " ", text).strip()


def _clean_heading(raw: str) -> str:
    """去掉“阶段 N：/ 知识点 N：”前缀与“（N 小时）”后缀；通用标题返回空串。"""
    title = _clean_text(raw)
    title = _STAGE_PREFIX.sub("", title)
    title = _KNOWLEDGE_PREFIX.sub("", title)
    title = _DURATION_SUFFIX.sub("", title).strip()
    title = re.sub(r"[（(]\s*[）)]", "", title).strip()
    title = re.sub(r"^[：:\-—]+|[：:\-—]+$", "", title).strip()
    if not title or title in GENERIC_SECTION_TITLES:
        return ""
    return title[:120]


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？；])", text)
    return [item.strip() for item in parts if item.strip()]


def _parse_sections(body: str) -> list[tuple[str, list[str]]]:
    """把资源正文拆成（小节标题, 段落/列表行），跳过通用与空小节。"""
    sections: list[tuple[str, list[str]]] = []
    title = ""
    buffer: list[str] = []
    in_code = False
    for raw in (body or "").splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        bold = _BOLD_HEADING.match(line)
        md = _MD_HEADING.match(line)
        if bold or md:
            if title and buffer:
                sections.append((title, buffer))
            title = _clean_heading((bold or md).group(1))
            buffer = []
            continue
        if not title or not line:
            continue
        if _LIST_PREFIX.match(line):
            buffer.append(_clean_text(_LIST_PREFIX.sub("", line)))
        else:
            buffer.append(_clean_text(line))
    if title and buffer:
        sections.append((title, buffer))
    return sections


def _classify_point(title: str) -> str:
    """按标题关键词判定知识点类型；没有命中按概念处理。"""
    if any(key in title for key in ("误区", "易错", "错误", "坑")):
        return "common_error"
    if any(key in title for key in ("计算", "推导", "公式", "指标", "比率", "估值")):
        return "calculation"
    if any(key in title for key in ("步骤", "方法", "流程", "路径", "操作", "取数", "配置")):
        return "method"
    if any(key in title for key in ("应用", "案例", "实战", "项目", "练习", "底稿")):
        return "application"
    return "concept"


def _build_summary(lines: list[str], resource_title: str) -> str:
    """用资源正文拼出至少 150 字的总结；不足时补真实来源说明，不编造结论。"""
    paragraphs = [item for item in lines if item and not item.startswith(("http", "|---"))]
    summary = "".join(paragraphs)
    if len(summary) < MIN_SUMMARY_CHARS:
        summary += (
            f"该知识点来自站内学习资源《{resource_title}》，原文给出了对应的示例、操作步骤与检查口径，"
            "可以按原文顺序逐步验证，并把每一步的输入、输出与判断依据记录下来。"
        )
    return _clean_text(summary)[:1500]


def _build_key_points(lines: list[str], summary: str) -> list[str]:
    """优先用列表要点；不足 3 条时从正文句子里补，截断到 80 字。

    这里的 summary 传原始正文（不含“该知识点来自站内资源”的来源补句），
    避免把来源说明当成知识要点。
    """
    points: list[str] = []
    for item in lines:
        text = _clean_text(item)
        if not text or len(text) > 120 or is_vague_only(text):
            continue
        points.append(text[:80])
    if len(points) < 3:
        for sentence in _split_sentences(summary):
            text = sentence.strip("。；， ")
            if text and text not in points and not is_vague_only(text):
                points.append(text[:80])
            if len(points) >= 6:
                break
    return points[:6]


def _build_exercises(
    title: str, summary: str, key_points: list[str], practice: list[str]
) -> list[dict]:
    """生成 2 道可核对答案的练习：题目来自知识点，答案取自真实总结/练习要求。"""
    exercises = [
        {
            "question": f"请用自己的话说明「{title}」的核心内容、适用条件与关键结论。",
            "answer": summary[:1200],
            "explanation": (
                "参考答案即本知识点的总结；若无法覆盖定义、条件、结论三部分，"
                "需要回到原始资料补齐。"
            ),
            "difficulty": "basic",
        }
    ]
    if practice:
        exercises.append(
            {
                "question": practice[0][:500],
                "answer": (
                    "按站内资源给出的步骤完成，并逐条对照要点自检："
                    + "；".join(key_points[:4])
                ),
                "explanation": (
                    f"该练习对应知识点「{title}」，完成后对照要点检查步骤是否完整、"
                    "产出是否可核对。"
                ),
                "difficulty": "medium",
            }
        )
    else:
        exercises.append(
            {
                "question": f"结合一个真实任务，说明「{title}」的操作步骤，并指出一个常见错误。",
                "answer": "按要点描述输入、处理与输出：" + "；".join(key_points[:4]),
                "explanation": (
                    "评分看三点：步骤是否完整、产出是否可检查、"
                    "错误是否说明成因与规避方式。"
                ),
                "difficulty": "medium",
            }
        )
    return exercises


def _resource_matches(resource: LearningResource, skill_name: str) -> bool:
    keyword = normalize_tag(skill_name).casefold()
    if not keyword:
        return False
    haystack = " ".join(
        [resource.title or "", *(str(item) for item in (resource.tags or []))]
    ).casefold()
    return keyword in haystack


def _practice_items(body: str) -> list[str]:
    """抽取“可执行练习”小节的列表项，作为练习题干。"""
    items: list[str] = []
    in_practice = False
    in_code = False
    for raw in (body or "").splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        md = _MD_HEADING.match(line)
        if md:
            in_practice = _clean_text(md.group(1)) in {"可执行练习", "练习"}
            continue
        if not in_practice or not line:
            continue
        if _LIST_PREFIX.match(line):
            items.append(_clean_text(_LIST_PREFIX.sub("", line))[:500])
    return items


def _points_from_resource(resource: LearningResource) -> list[dict]:
    body = resource.body_markdown or ""
    practice = _practice_items(body)
    points: list[dict] = []
    for title, lines in _parse_sections(body):
        # 只用有正文段落的小节，避免把纯目录标题当成知识点
        if not any(len(line) >= 20 for line in lines):
            continue
        summary = _build_summary(lines, resource.title)
        if len(summary) < MIN_SUMMARY_CHARS:
            continue
        raw_summary = _clean_text("".join(lines))
        key_points = _build_key_points(lines, raw_summary)
        if len(key_points) < 3:
            continue
        points.append(
            {
                "title": title,
                "category": _classify_point(title),
                "summary": summary,
                "key_points": key_points,
                "exercises": _build_exercises(title, summary, key_points, practice),
                "source_hint": resource.title[:160],
            }
        )
        if len(points) >= MAX_POINTS_PER_RESOURCE:
            break
    return points


def _generic_gap_point(gap: dict) -> dict:
    """没有匹配资源时的知识点：只拼装岗位与画像事实，不虚构学科结论。"""
    required = LEVEL_TEXT.get(gap["required_level"], gap["required_level"])
    current = LEVEL_TEXT.get(gap.get("user_level") or "", "尚未记录")
    priority = {"HIGH": "高", "MEDIUM": "中", "LOW": "低"}.get(
        gap.get("priority", "MEDIUM"), "中"
    )
    title = f"{gap['skill_name']} 的关键概念与岗位应用"
    summary = (
        f"本知识点聚焦「{gap['skill_name']}」：目标岗位对该技能的要求为{required}水平，"
        f"当前画像记录为{current}，缺口优先级为{priority}。"
        "学习时先确认该技能的输入、输出与适用边界，再按“概念—步骤—验证”的顺序推进："
        "第一步能用自己的话说明核心术语与前置条件，第二步在真实任务中按完整步骤操作并记录判断依据，"
        "第三步用一个小练习验证结论是否成立并整理出错点。"
        "完成后应能独立解释该技能在岗位任务中的作用，并指出至少一个常见误用场景。"
    )
    key_points = [
        f"目标要求：{required}水平（{gap['required_level']}）",
        f"当前画像：{current}",
        f"缺口优先级：{priority}",
        "至少完成 2 道练习并对照答案复盘",
    ]
    return {
        "title": title,
        "category": "concept",
        "summary": _clean_text(summary),
        "key_points": key_points,
        "exercises": _build_exercises(title, summary, key_points, []),
        "source_hint": None,
        "skill_code": gap.get("skill_code"),
        "skill_name": gap["skill_name"],
        "required_level": gap["required_level"],
        "priority": gap.get("priority", "MEDIUM"),
    }


def _generic_profile_point(completeness: int, target_title: str) -> dict:
    title = "求职画像与项目证据梳理"
    summary = (
        f"当前画像完整度为 {completeness}/100，"
        f"尚不足以支撑「{target_title or '目标岗位'}」的个性化知识点规划。"
        "本知识点聚焦把已有经历整理成可核对的求职证据：先补齐专业、毕业年份、城市与目标岗位，"
        "再逐段梳理项目或实习的背景、个人动作、使用工具与量化结果。"
        "整理时以事实为准，每个结论都要能对应到具体任务或数据；无法量化的部分说明口径与范围，"
        "不要用形容词替代证据。完成后应能在一分钟内讲清一段经历的目标、做法与结果。"
    )
    key_points = [
        f"当前画像完整度：{completeness}/100",
        "补齐专业、毕业年份、城市与目标岗位",
        "每段经历写清背景、动作、工具与结果",
        "结论必须能对应到可核对的事实",
    ]
    return {
        "title": title,
        "category": "method",
        "summary": _clean_text(summary),
        "key_points": key_points,
        "exercises": _build_exercises(title, summary, key_points, []),
        "source_hint": None,
        "skill_code": None,
        "skill_name": None,
        "required_level": None,
        "priority": "MEDIUM",
    }


async def _published_resources(db: AsyncSession) -> list[LearningResource]:
    return list(
        (
            await db.scalars(
                select(LearningResource)
                .where(LearningResource.status == "PUBLISHED")
                .order_by(LearningResource.sort_weight.desc(), LearningResource.created_at)
                .limit(60)
            )
        ).all()
    )


async def _template_knowledge_points(
    db: AsyncSession,
    gaps: list[dict],
    *,
    completeness: int,
    target_title: str,
) -> list[dict]:
    """模板兜底：优先按技能缺口匹配站内资源，没有资源时退回事实拼装。"""
    resources = await _published_resources(db)
    points: list[dict] = []
    used_titles: set[str] = set()

    for gap in gaps:
        if len(points) >= MAX_KNOWLEDGE_POINTS:
            break
        matched = [item for item in resources if _resource_matches(item, gap["skill_name"])]
        added = False
        for resource in matched[:2]:
            for point in _points_from_resource(resource):
                key = point["title"].casefold()
                if key in used_titles:
                    continue
                used_titles.add(key)
                points.append(
                    {
                        **point,
                        "skill_code": gap.get("skill_code"),
                        "skill_name": gap["skill_name"],
                        "required_level": gap["required_level"],
                        "priority": gap.get("priority", "MEDIUM"),
                    }
                )
                added = True
                if len(points) >= MAX_KNOWLEDGE_POINTS:
                    break
            if added or len(points) >= MAX_KNOWLEDGE_POINTS:
                break
        if not added:
            point = _generic_gap_point(gap)
            if point["title"].casefold() not in used_titles:
                used_titles.add(point["title"].casefold())
                points.append(point)

    # 没有技能缺口：用站内资源兜底，仍没有资源就输出画像梳理知识点
    if not points:
        for resource in resources[:2]:
            for point in _points_from_resource(resource)[:2]:
                key = point["title"].casefold()
                if key in used_titles:
                    continue
                used_titles.add(key)
                points.append(
                    {
                        **point,
                        "skill_code": None,
                        "skill_name": None,
                        "required_level": None,
                        "priority": "MEDIUM",
                    }
                )
                if len(points) >= MAX_KNOWLEDGE_POINTS:
                    break
    if not points:
        points.append(_generic_profile_point(completeness, target_title))
    return points[:MAX_KNOWLEDGE_POINTS]


def _task_from_point(point: dict, sort_order: int) -> StudyPlanTask:
    return StudyPlanTask(
        week_index=1,
        sort_order=sort_order,
        title=point["title"][:120],
        description="",
        category=point.get("category", "concept"),
        summary=point["summary"],
        key_points=list(point.get("key_points") or []),
        exercises=list(point.get("exercises") or []),
        source_hint=point.get("source_hint"),
        skill_code=point.get("skill_code"),
        skill_name=point.get("skill_name"),
        required_level=point.get("required_level"),
        priority=point.get("priority", "MEDIUM"),
        estimated_hours=0,
    )


async def _template_tasks(
    db: AsyncSession,
    gaps: list[dict],
    *,
    completeness: int,
    target_title: str,
) -> list[StudyPlanTask]:
    points = await _template_knowledge_points(
        db,
        gaps,
        completeness=completeness,
        target_title=target_title,
    )
    return [
        _task_from_point(point, index) for index, point in enumerate(points)
    ][: settings.study_plan_max_tasks]


def _tasks_from_draft(draft, gaps: list[dict]) -> list[StudyPlanTask]:
    """把 AI 知识点草稿映射为库内任务；技能编码/优先级回填自真实差距。"""
    gap_by_name = {gap["skill_name"].casefold(): gap for gap in gaps}
    tasks: list[StudyPlanTask] = []
    for point in draft.knowledge_points:
        title_key = point.title.casefold()
        gap = next(
            (
                item
                for name, item in gap_by_name.items()
                if name and name in title_key
            ),
            None,
        )
        tasks.append(
            StudyPlanTask(
                week_index=1,
                sort_order=len(tasks),
                title=point.title[:120],
                description="",
                category=point.category,
                summary=point.summary,
                key_points=list(point.key_points),
                exercises=[item.model_dump() for item in point.exercises],
                source_hint=point.source_hint,
                skill_code=gap["skill_code"] if gap else None,
                skill_name=gap["skill_name"] if gap else None,
                required_level=gap["required_level"] if gap else None,
                priority=gap["priority"] if gap else "MEDIUM",
                estimated_hours=0,
            )
        )
        if len(tasks) >= settings.study_plan_max_tasks:
            break
    return tasks


async def _resource_facts(
    db: AsyncSession, gaps: list[dict]
) -> tuple[ResourceFacts, ...]:
    """把匹配到的站内资源交给模型，用于填充 source_hint。"""
    resources = await _published_resources(db)
    if not resources:
        return ()
    names = [gap["skill_name"] for gap in gaps]
    matched = [
        item for item in resources if any(_resource_matches(item, name) for name in names)
    ]
    selected = (matched or resources)[:8]
    return tuple(
        ResourceFacts(
            title=(item.title or "")[:120],
            resource_type="OTHER",
            url=None,
            cost_level="FREE",
            skills=[str(tag)[:64] for tag in (item.tags or [])][:5],
        )
        for item in selected
        if item.title
    )


def _task_problems(task: StudyPlanTask) -> list[str]:
    """落库前的知识点质量检查：时长/阶段表述与空话一律拒绝。"""
    return check_learning_point(
        summary=task.summary or "",
        key_points=list(task.key_points or []),
        exercises=list(task.exercises or []),
    )


def _ensure_valid_tasks(
    tasks: list[StudyPlanTask],
    *,
    completeness: int,
    target_title: str,
) -> list[StudyPlanTask]:
    """过滤不合规任务；全部被过滤时降级到画像梳理知识点。"""
    valid = [task for task in tasks if not _task_problems(task)]
    if len(valid) != len(tasks):
        logger.warning(
            "学习规划模板任务未通过质量校验，已丢弃 %s 条：%s",
            len(tasks) - len(valid),
            [task.title for task in tasks if _task_problems(task)][:3],
        )
    if valid:
        return valid
    fallback = _task_from_point(
        _generic_profile_point(completeness, target_title), 0
    )
    return [fallback]


async def _generate_tasks(
    db: AsyncSession,
    user: User,
    profile: dict,
    job: Job | None,
    payload: StudyPlanCreate,
    gaps: list[dict],
    target_title: str,
) -> tuple[list[StudyPlanTask], str, dict | None]:
    """优先走 BYOK 真实模型；未配置或失败时回退站内资源模板。"""
    completeness = int(profile.get("profile_completeness") or 0)
    pipeline, reason = await ai_generation.create_pipeline(db, user.id)
    if pipeline is None:
        tasks = await _template_tasks(
            db,
            gaps,
            completeness=completeness,
            target_title=target_title,
        )
        return (
            _ensure_valid_tasks(
                tasks, completeness=completeness, target_title=target_title
            ),
            "rule-based",
            ai_generation.rule_trace(reason, settings.report_model_name),
        )

    try:
        facts = await ai_generation.build_profile_facts(db, user)
        known_gaps = [
            SkillGap(
                skill_name=gap["skill_name"],
                required_level=gap["required_level"],
                user_level=gap["user_level"],
                priority=gap["priority"],
            )
            for gap in gaps[:8]
        ]
        outcome = await pipeline.generate_learning_plan(
            profile=facts,
            target_title=target_title,
            resources=await _resource_facts(db, gaps),
            known_gaps=known_gaps or None,
            user_id=user.id,
        )
    except Exception:
        logger.exception("学习规划 AI 编排调用失败 user_id=%s", user.id)
        tasks = await _template_tasks(
            db,
            gaps,
            completeness=completeness,
            target_title=target_title,
        )
        return (
            _ensure_valid_tasks(
                tasks, completeness=completeness, target_title=target_title
            ),
            "rule-based",
            ai_generation.rule_trace("pipeline_error", settings.report_model_name),
        )

    trace = ai_generation.outcome_trace(outcome)
    if outcome.source_tier in {"llm", "precomputed"}:
        tasks = _tasks_from_draft(outcome.content, gaps)
        invalid = [task for task in tasks if _task_problems(task)]
        if invalid:
            logger.warning(
                "学习规划模型输出未通过质量校验 user_id=%s invalid=%s",
                user.id,
                [task.title for task in invalid][:3],
            )
        elif tasks:
            await ai_generation.record_usage_if_llm(db, user.id, outcome)
            return tasks, "llm", trace

    # 模型调用失败 / 输出不可用：保留模板知识点，trace 中带可读原因
    tasks = await _template_tasks(
        db,
        gaps,
        completeness=completeness,
        target_title=target_title,
    )
    return (
        _ensure_valid_tasks(
            tasks, completeness=completeness, target_title=target_title
        ),
        "rule-based",
        trace,
    )


async def _plan_context(
    db: AsyncSession, user: User, payload: StudyPlanCreate
) -> dict:
    """计算画像、岗位与技能差距：创建时先落库，后台生成时按同一口径复算。"""
    profile = await profile_service.serialize_profile(db, user)
    job = await _target_job(db, payload, profile["target_job_titles"] or [])
    titles = [
        payload.target_job_title or "",
        job.title if job else "",
        *(profile["target_job_titles"] or []),
    ]
    role = await job_profiles.resolve_role(db, titles)
    job_skills = await _job_skills(db, job.id) if job else []
    skills = _merge_role_skills(job_skills, role.skills if role else None)
    gaps, matched = _skill_gaps(skills, await _user_skill_map(db, user.id))

    requested_title = (
        (payload.target_job_title or "").strip()
        or (job.title if job else "")
        or (role.role_name if role else "")
        or (profile["target_job_titles"][0] if profile["target_job_titles"] else "")
    )
    direction_status = "MATCHED" if role else "RESOURCE_PENDING"

    if job:
        plan_title = f"{job.title} · 知识点学习规划"
    elif role:
        plan_title = f"{role.role_name} · 知识点学习规划"
    else:
        plan_title = "求职能力知识点计划"

    gap_summary = {
        "matched": matched,
        "total": len(skills),
        "gap_count": len(gaps),
        "skills": gaps[:10],
        "profile_completeness": profile["profile_completeness"],
        "focus": payload.focus,
        "role_key": role.role_key if role else None,
        "role_name": role.role_name if role else None,
        "direction_status": direction_status,
        "category": role.category if role else CATEGORY_COMPUTER,
        "fallback_tags": job_profiles.fallback_tags_for(role),
        "requested_job_title": requested_title,
    }
    return {
        "profile": profile,
        "job": job,
        "role": role,
        "skills": skills,
        "gaps": gaps,
        "gap_summary": gap_summary,
        "plan_title": plan_title,
        "requested_title": requested_title,
        "direction_status": direction_status,
    }


def _set_generation_stage(plan: StudyPlan, stage: str) -> None:
    trace = dict(plan.ai_trace or {})
    meta = dict(trace.get("generation") or {})
    meta["stage"] = stage
    trace["generation"] = meta
    plan.ai_trace = trace


def _finished_trace(ai_trace: dict | None, previous: dict) -> dict:
    """保留创建时的请求快照与开始时间，写入完成阶段。"""
    trace = dict(ai_trace or {})
    meta = dict(previous.get("generation") or {})
    meta.update({"stage": "done", "finished_ts": time.time()})
    trace["generation"] = meta
    trace["request"] = previous.get("request")
    return trace


async def create_plan(
    db: AsyncSession, user: User, payload: StudyPlanCreate
) -> tuple[dict, bool]:
    """创建学习规划：立即返回 GENERATING，生成由后台任务执行。

    同一用户同一时间只允许一个生成中计划；重复提交直接复用原计划，
    避免刷新或连点导致重复消耗 token。
    """
    async with _admission_lock():
        existing = await db.scalar(
            select(StudyPlan)
            .where(
                StudyPlan.user_id == user.id,
                StudyPlan.status == PLAN_GENERATING,
            )
            .order_by(StudyPlan.created_at.desc())
            .limit(1)
        )
        if existing is not None:
            if not _is_generation_stale(existing):
                return _plan_dict(existing, []), False
            _mark_generation_failed(
                existing,
                code="generation_stale",
                text="上一次生成已超时，可以重新发起",
            )
            await db.commit()

        context = await _plan_context(db, user, payload)
        plan = StudyPlan(
            user_id=user.id,
            title=context["plan_title"],
            target_job_id=context["job"].id if context["job"] else None,
            target_job_title=context["requested_title"],
            # 历史列保留默认值，不再作为业务输入或输出
            horizon_weeks=4,
            status=PLAN_GENERATING,
            generated_by="rule-based",
            gap_summary=context["gap_summary"],
            ai_trace={
                "generation": {"stage": "queued", "started_ts": time.time()},
                "request": {
                    "target_job_id": payload.target_job_id,
                    "target_job_title": payload.target_job_title,
                    "focus": list(payload.focus or []),
                },
            },
        )
        db.add(plan)

        requested_title = context["requested_title"]
        if requested_title:
            role = context["role"]
            detected = (
                role.skills
                if role is not None
                else [item["name"] for item in context["skills"]]
            )
            db.add(
                LearningDemandFeedback(
                    user_id=user.id,
                    target_job_title=requested_title[:128],
                    role_key=role.role_key if role else None,
                    role_name=role.role_name if role else None,
                    direction_status=context["direction_status"],
                    detected_skills=job_profiles.normalize_skill_names(detected),
                    source="STUDY_PLAN",
                )
            )

        await db.flush()
        await db.commit()
        await db.refresh(plan)
        return _plan_dict(plan, []), True


async def run_plan_generation(plan_id: str) -> None:
    """后台生成知识点：独立会话，失败/超时都落成可重试的 FAILED 状态。"""
    async with db_session.session_scope() as db:
        plan = await db.get(StudyPlan, plan_id)
        if plan is None or plan.status != PLAN_GENERATING:
            return
        user = await db.get(User, plan.user_id)
        if user is None:
            _mark_generation_failed(
                plan, code="user_missing", text="用户不存在，无法生成学习计划", retryable=False
            )
            await db.commit()
            return

        trace = dict(plan.ai_trace or {})
        try:
            payload = StudyPlanCreate(**dict(trace.get("request") or {}))
        except Exception:
            _mark_generation_failed(
                plan, code="invalid_request", text="请求参数缺失，请重新创建", retryable=True
            )
            await db.commit()
            return

        _set_generation_stage(plan, "generating")
        await db.commit()

        try:
            context = await _plan_context(db, user, payload)
            tasks, generated_by, ai_trace = await asyncio.wait_for(
                _generate_tasks(
                    db,
                    user,
                    context["profile"],
                    context["job"],
                    payload,
                    context["gaps"],
                    context["requested_title"],
                ),
                timeout=settings.study_plan_generation_timeout_seconds,
            )
            problems = [
                (task.title, items) for task in tasks if (items := _task_problems(task))
            ]
            if problems:
                # 最后一道闸：任何不合规内容都不允许落库
                logger.error("学习规划内容未通过质量校验 tasks=%s", problems[:3])
                raise ApiError(60010, "学习规划内容未通过质量校验，请稍后重试")

            _set_generation_stage(plan, "validating")
            await db.commit()

            plan.title = context["plan_title"]
            plan.target_job_id = context["job"].id if context["job"] else None
            plan.target_job_title = context["requested_title"]
            plan.gap_summary = context["gap_summary"]
            plan.generated_by = generated_by
            plan.ai_trace = _finished_trace(ai_trace, trace)
            for task in tasks:
                task.plan_id = plan.id
                db.add(task)

            # 未定口径：学习规划是否扣额度，默认不扣（TODO：产品确认后打开配置）
            if settings.study_plan_consume_quota:
                await consume_quota(db, user)

            plan.status = PLAN_ACTIVE
            await db.commit()
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            logger.warning("学习规划生成超时 plan_id=%s", plan_id)
            _mark_generation_failed(
                plan,
                code="generation_timeout",
                text="生成超时，请稍后重试",
            )
            await db.commit()
        except ApiError as exc:
            _mark_generation_failed(
                plan, code=str(exc.code), text=exc.message or "生成失败，请重试"
            )
            await db.commit()
        except Exception:
            logger.exception("学习规划后台生成失败 plan_id=%s", plan_id)
            _mark_generation_failed(
                plan, code="generation_failed", text="生成失败，请稍后重试"
            )
            await db.commit()


async def recover_interrupted_plans() -> int:
    """启动兜底：进程启动时仍处于 GENERATING 的计划一律标记为可重试失败。

    该恢复逻辑依赖“单 worker、生成在进程内”的部署假设：进程重启后，上一个进程里
    正在跑的生成任务必然已经结束（没有其它 worker 会接管），因此不需要等待超时。
    若未来改为多 worker 或独立任务队列，启动时不能直接回收全部 GENERATING，
    应改为按任务归属/心跳判断，详见 docs/deploy 下的部署说明。
    """
    async with db_session.session_scope() as db:
        plans = list(
            (
                await db.scalars(
                    select(StudyPlan).where(StudyPlan.status == PLAN_GENERATING)
                )
            ).all()
        )
        for plan in plans:
            _mark_generation_failed(
                plan,
                code="generation_interrupted",
                text="服务重启导致生成中断，请重新发起",
            )
        if plans:
            await db.commit()
            logger.warning("学习规划：启动时回收 %s 个生成中的残留计划", len(plans))
        return len(plans)


async def list_plans(
    db: AsyncSession, user_id: str, *, page: int, page_size: int, status: str | None = None
) -> dict:
    conditions = [StudyPlan.user_id == user_id]
    if status:
        conditions.append(StudyPlan.status == status)
    total = (await db.scalar(select(func.count()).select_from(StudyPlan).where(*conditions))) or 0
    plans = (
        await db.scalars(
            select(StudyPlan)
            .where(*conditions)
            .order_by(StudyPlan.created_at.desc(), StudyPlan.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    items: list[dict] = []
    if plans:
        plan_ids = [item.id for item in plans]
        rows = await db.execute(
            select(StudyPlanTask.plan_id, StudyPlanTask.status)
            .where(StudyPlanTask.plan_id.in_(plan_ids))
        )
        counters: dict[str, list[int]] = {}
        for plan_id, task_status in rows:
            bucket = counters.setdefault(plan_id, [0, 0])
            bucket[1] += 1
            if task_status == "DONE":
                bucket[0] += 1
        items = [
            _summary_dict(item, *counters.get(item.id, [0, 0])) for item in plans
        ]

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def _get_plan(db: AsyncSession, user_id: str, plan_id: str) -> StudyPlan:
    plan = await db.scalar(
        select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.user_id == user_id)
    )
    if plan is None:
        raise ApiError(10002, "学习规划不存在")
    return plan


async def get_plan(db: AsyncSession, user_id: str, plan_id: str) -> dict:
    plan = await _get_plan(db, user_id, plan_id)
    tasks = list(
        (
            await db.scalars(
                select(StudyPlanTask)
                .where(StudyPlanTask.plan_id == plan.id)
                .order_by(StudyPlanTask.week_index, StudyPlanTask.sort_order)
            )
        ).all()
    )
    return _plan_dict(plan, tasks)


async def update_task_status(
    db: AsyncSession,
    user_id: str,
    plan_id: str,
    task_id: str,
    status: str,
) -> dict:
    plan = await _get_plan(db, user_id, plan_id)
    task = await db.scalar(
        select(StudyPlanTask).where(
            StudyPlanTask.id == task_id, StudyPlanTask.plan_id == plan.id
        )
    )
    if task is None:
        raise ApiError(10002, "学习任务不存在")
    task.status = status
    task.completed_at = utcnow() if status == "DONE" else None
    await db.commit()
    await db.refresh(task)
    return _task_dict(task)


__all__ = [
    "create_plan",
    "get_plan",
    "list_plans",
    "recover_interrupted_plans",
    "run_plan_generation",
    "update_task_status",
]
