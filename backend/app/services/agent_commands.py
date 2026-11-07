"""智能体命令入口：后端解析 `/help`、`/gaps`、`/metric`、`/resources`。

设计原则：
- 命令解析不依赖模型：`/help`、`/metric`、`/resources` 只查本地知识库；
- `/gaps` 需要登录，复用学习规划的岗位技能差距计算，不调用模型；
- 未知命令返回 10010，不抛 500；知识库不可用时仍返回静态说明，命令入口不整体失败。
"""

from __future__ import annotations

import hashlib
import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models import AgentKnowledgeEntry, Job, User
from app.schemas.study_plan import StudyPlanCreate
from app.services import agent_knowledge
from app.services import profile as profile_service
from app.services import study_plan as study_service

logger = logging.getLogger("app.agent_commands")

_COMMAND_RE = re.compile(r"^/([A-Za-z][A-Za-z0-9_-]*)(?:\s+([\s\S]*))?$")
MAX_ARGUMENT_CHARS = 100


def command_specs() -> list[dict]:
    """可用 skill 清单；`/help` 与前端命令面板共用同一份静态定义。"""
    return [
        {
            "name": "help",
            "usage": "/help [关键词]",
            "description": "列出可用命令；带关键词时检索本地知识库",
            "requires_auth": False,
        },
        {
            "name": "gaps",
            "usage": "/gaps [岗位ID或岗位名称]",
            "description": "查看与目标岗位的技能差距；不传参数时使用画像中的目标岗位",
            "requires_auth": True,
        },
        {
            "name": "metric",
            "usage": "/metric <指标>",
            "description": "解释数据口径：薪资、行业、发布时间、匹配度、覆盖率、样本量",
            "requires_auth": False,
        },
        {
            "name": "resources",
            "usage": "/resources [技能]",
            "description": "查找学习资源：Python、SQL、面试准备等",
            "requires_auth": False,
        },
    ]


def _parse(command: str) -> tuple[str, str]:
    text = command.strip()
    match = _COMMAND_RE.fullmatch(text)
    if match is None:
        raise ApiError(10010, "命令必须以 / 开头，发送 /help 查看可用命令")
    argument = (match.group(2) or "").strip()
    if len(argument) > MAX_ARGUMENT_CHARS:
        raise ApiError(
            10001, f"命令参数过长（最多 {MAX_ARGUMENT_CHARS} 字符），请缩短后重试"
        )
    return match.group(1).lower(), argument


def _base_payload(
    *,
    name: str,
    answer: str,
    entries: list[AgentKnowledgeEntry] | None = None,
    data: dict | None = None,
    user: User | None,
    requires_auth: bool = False,
    skills: list[dict] | None = None,
) -> dict:
    payload = {
        "command": f"/{name}",
        "intent": name,
        "answer": answer,
        "entries": [agent_knowledge.entry_payload(item) for item in (entries or [])],
        "data": data,
        "requires_auth": requires_auth,
        "authenticated": user is not None,
        "model_used": False,
        "suggestions": ["/help", "/gaps", "/metric 薪资", "/resources SQL"],
    }
    if skills is not None:
        payload["skills"] = skills
    return payload


async def _ensure_seeded(db: AsyncSession) -> None:
    try:
        await agent_knowledge.ensure_seeded(db)
    except Exception:  # noqa: BLE001 知识库初始化失败不应阻断命令入口
        logger.warning("Agent 知识库初始化失败，命令仍返回静态说明", exc_info=True)


async def _search(
    db: AsyncSession,
    query: str,
    *,
    categories: tuple[str, ...] | None = None,
    limit: int = 4,
) -> list[AgentKnowledgeEntry]:
    await _ensure_seeded(db)
    try:
        return await agent_knowledge.search_knowledge(
            db, query, categories=categories, limit=limit
        )
    except Exception:  # noqa: BLE001 检索失败返回空结果，不打断命令
        # 不记录原始 query：命令参数可能包含学号/手机号等个人信息
        logger.warning(
            "知识库检索失败 query_len=%s query_hash=%s",
            len(query),
            hashlib.sha256(query.encode("utf-8")).hexdigest()[:12],
            exc_info=True,
        )
        return []


async def _list(
    db: AsyncSession, *, category: str | None = None, limit: int = 8
) -> list[AgentKnowledgeEntry]:
    await _ensure_seeded(db)
    try:
        return await agent_knowledge.list_entries(db, category=category, limit=limit)
    except Exception:  # noqa: BLE001
        logger.warning("知识库列表读取失败 category=%s", category, exc_info=True)
        return []


def _format_entries(entries: list[AgentKnowledgeEntry]) -> str:
    parts = []
    for item in entries:
        parts.append(f"《{item.title}》\n{item.content}")
    return "\n\n".join(parts)


async def _help(db: AsyncSession, user: User | None, keyword: str) -> dict:
    intro = (
        "可用命令（本地知识库，不需要配置模型）：\n"
        + "\n".join(
            f"- {item['usage']}：{item['description']}"
            + ("（需登录）" if item["requires_auth"] else "")
            for item in command_specs()
        )
    )
    entries: list[AgentKnowledgeEntry] = []
    if keyword:
        entries = await _search(db, keyword, limit=4)
        if entries:
            answer = f"{intro}\n\n与「{keyword}」相关的知识条目：\n{_format_entries(entries)}"
        else:
            answer = (
                f"{intro}\n\n知识库暂未收录与「{keyword}」相关的说明，"
                "可尝试 /metric 或 /resources。"
            )
    else:
        answer = intro
    return _base_payload(
        name="help",
        answer=answer,
        entries=entries,
        user=user,
        skills=command_specs(),
    )


async def _metric(db: AsyncSession, user: User | None, keyword: str) -> dict:
    if not keyword:
        entries = await _list(db, category="DATA_METRIC", limit=10)
        names = (
            "、".join(item.title.replace("口径", "") for item in entries)
            or "薪资、行业、发布时间、匹配度、覆盖率、样本量"
        )
        answer = f"可解释的数据口径：{names}。用法：/metric <指标>，例如 /metric 薪资。"
        return _base_payload(name="metric", answer=answer, entries=entries, user=user)

    entries = await _search(db, keyword, categories=("DATA_METRIC",), limit=3)
    if not entries:
        entries = await _search(db, keyword, limit=3)
    if entries:
        answer = f"与「{keyword}」相关的数据口径：\n{_format_entries(entries)}"
    else:
        answer = (
            f"知识库暂未收录与「{keyword}」相关的数据口径；"
            f"可尝试 /help {keyword} 或 /resources。"
        )
    return _base_payload(name="metric", answer=answer, entries=entries, user=user)


async def _resources(db: AsyncSession, user: User | None, keyword: str) -> dict:
    if not keyword:
        entries = await _list(db, category="LEARNING_RESOURCE", limit=10)
        topics = (
            "、".join(item.title.replace("学习资源", "").strip() for item in entries)
            or "Python、SQL、面试准备"
        )
        answer = f"可查询的学习资源：{topics}。用法：/resources <技能>，例如 /resources SQL。"
        return _base_payload(name="resources", answer=answer, entries=entries, user=user)

    entries = await _search(db, keyword, categories=("LEARNING_RESOURCE",), limit=3)
    if not entries:
        entries = await _search(db, keyword, limit=3)
    if entries:
        answer = f"与「{keyword}」相关的学习资源：\n{_format_entries(entries)}"
    else:
        answer = (
            f"知识库暂未收录与「{keyword}」相关的学习资源；"
            "可尝试 /resources（不带参数）查看现有主题。"
        )
    return _base_payload(name="resources", answer=answer, entries=entries, user=user)


async def _gaps(db: AsyncSession, user: User | None, target: str) -> dict:
    if user is None:
        raise ApiError(20001, "查看能力缺口需要先登录")

    profile = await profile_service.serialize_profile(db, user)
    if target:
        # 先按岗位 ID 精确匹配；未命中再按名称模糊匹配，兼容前端展示的非 UUID 标识
        job = await db.scalar(
            select(Job).where(Job.id == target, Job.status == "PUBLISHED")
        )
        if job is None:
            if len(target) > 64:
                raise ApiError(10001, "岗位名称过长，请使用岗位 ID 或更短的名称")
            payload = StudyPlanCreate(target_job_title=target)
            job = await study_service._target_job(db, payload, [])
    else:
        payload = StudyPlanCreate()
        job = await study_service._target_job(
            db, payload, profile["target_job_titles"] or []
        )

    if job is None:
        answer = (
            "还没有确定目标岗位。请先在个人中心填写目标岗位，"
            "或使用 /gaps <岗位名称> 指定一个岗位。"
        )
        return _base_payload(
            name="gaps", answer=answer, user=user, requires_auth=True
        )

    job_skills = await study_service._job_skills(db, job.id)
    gaps, matched = study_service._skill_gaps(
        job_skills, await study_service._user_skill_map(db, user.id)
    )
    lines = [
        f"目标岗位：{job.title}（{job.city or '城市未公开'}）",
        f"岗位要求技能 {len(job_skills)} 项，已匹配 {matched} 项，缺口 {len(gaps)} 项。",
    ]
    if gaps:
        lines.append("技能缺口：")
        for gap in gaps[:10]:
            lines.append(
                f"- {gap['skill_name']}：要求 {gap['required_level']}，"
                f"当前 {gap['user_level'] or '未掌握'}，优先级 {gap['priority']}"
            )
    else:
        lines.append("当前画像已满足该岗位列出的全部技能要求。")
    lines.append("可在「学习规划」页按缺口生成周任务，或使用 /resources <技能> 查找学习资源。")

    return _base_payload(
        name="gaps",
        answer="\n".join(lines),
        user=user,
        requires_auth=True,
        data={
            "target_job": {"id": job.id, "title": job.title, "city": job.city},
            "matched": matched,
            "total": len(job_skills),
            "gaps": gaps[:10],
        },
    )


async def run_command(db: AsyncSession, user: User | None, command: str) -> dict:
    name, argument = _parse(command)
    if name not in {"help", "gaps", "metric", "resources"}:
        raise ApiError(10010, f"不支持的命令：/{name}，发送 /help 查看可用命令")
    if name == "help":
        return await _help(db, user, argument)
    if name == "gaps":
        return await _gaps(db, user, argument)
    if name == "metric":
        return await _metric(db, user, argument)
    return await _resources(db, user, argument)


__all__ = ["command_specs", "run_command"]
