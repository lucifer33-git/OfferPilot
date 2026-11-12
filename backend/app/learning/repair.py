"""存量学习内容治理：清理“阶段 + 时长”正文，回填缺失的知识点。

背景：早期学习资源由阶段性目录生成，`study_plan_tasks` 也只存了一段
`description`（`key_points` 为空）。新链路已禁止这种结构，但存量数据需要
一次性处理，否则前端仍会显示“阶段 3：JavaScript 语言核心（16 小时）”。

入口：
- `repair_learning_content(db)`：清理资源正文 + 回填/标记旧任务；
- `audit_learning_content(db)`：返回数据库层面的可验证计数。
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.content_rules import find_forbidden_phrases
from app.models import LearningResource, StudyPlanTask
from app.services.study_plan import (
    _points_from_resource,
    _resource_matches,
    sanitize_legacy_text,
)

logger = logging.getLogger(__name__)

REBUILD_NOTICE = "该知识点来自旧版学习计划，缺少具体要点与练习，建议重新生成学习计划。"

_STAGE_HEADING = re.compile(r"^##\s*分阶段学习路径\s*$", re.MULTILINE)
_STAGE_BOLD = re.compile(
    r"^\*\*(?:阶段\s*\d+|第\s*\d+\s*周)\s*[:：]\s*(.+?)\*\*\s*$", re.MULTILINE
)
_DURATION_SUFFIX = re.compile(r"[（(][^）)]*(?:小时|分钟|天|周|月)[^）)]*[）)]\s*$")


def clean_stage_markdown(body: str) -> str:
    """把旧版阶段性正文改写为知识点标题，并清掉残留时长表述。"""
    text = str(body or "").replace("\r\n", "\n")
    text = _STAGE_HEADING.sub("## 知识点拆解", text)
    text = _STAGE_BOLD.sub(
        lambda match: "### " + _DURATION_SUFFIX.sub("", match.group(1)).strip(), text
    )
    for phrase in find_forbidden_phrases(text):
        text = text.replace(phrase, "")
    text = re.sub(r"[（(]\s*[）)]", "", text)
    return re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)


@dataclass
class ContentAudit:
    """数据库层面的验证结果；`ok` 为 True 表示可以交付。"""

    resources_total: int = 0
    resources_with_stage: int = 0
    resource_samples: list[str] = field(default_factory=list)
    tasks_total: int = 0
    tasks_without_points: int = 0
    tasks_without_points_and_stage: int = 0
    task_samples: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.resources_with_stage == 0 and self.tasks_without_points_and_stage == 0

    def as_dict(self) -> dict:
        data = asdict(self)
        data["ok"] = self.ok
        return data


async def audit_learning_content(db: AsyncSession) -> ContentAudit:
    """统计仍有阶段/时长正文的资源，以及“空知识点 + 阶段正文”的任务。"""
    audit = ContentAudit()

    resources = (await db.scalars(select(LearningResource))).all()
    audit.resources_total = len(resources)
    for resource in resources:
        hits = find_forbidden_phrases(resource.body_markdown or "")
        if hits:
            audit.resources_with_stage += 1
            if len(audit.resource_samples) < 5:
                audit.resource_samples.append(
                    f"{resource.slug}: {'、'.join(hits[:3])}"
                )

    tasks = (await db.scalars(select(StudyPlanTask))).all()
    audit.tasks_total = len(tasks)
    for task in tasks:
        points = [str(item).strip() for item in (task.key_points or []) if str(item).strip()]
        legacy_text = " ".join(
            filter(
                None,
                [
                    task.title or "",
                    task.summary or "",
                    task.description or "",
                    " ".join(points),
                ],
            )
        )
        hits = find_forbidden_phrases(legacy_text)
        if not points:
            audit.tasks_without_points += 1
            if hits:
                audit.tasks_without_points_and_stage += 1
                if len(audit.task_samples) < 5:
                    audit.task_samples.append(f"{task.id}: {'、'.join(hits[:3])}")
    return audit


def _match_point(task: StudyPlanTask, resources: list[LearningResource]) -> dict | None:
    """按技能名/标题为旧任务匹配资源，并取出最接近的知识点。"""
    candidates: list[LearningResource] = []
    if task.skill_name:
        candidates = [item for item in resources if _resource_matches(item, task.skill_name)]
    if not candidates:
        keyword = (task.title or "").casefold()
        candidates = [
            item
            for item in resources
            if keyword and keyword in (item.title or "").casefold()
        ]
    if not candidates:
        return None

    best: dict | None = None
    best_score = -1
    title = (task.title or "").casefold()
    for resource in candidates:
        for point in _points_from_resource(resource):
            point_title = str(point.get("title") or "").casefold()
            score = sum(1 for char in set(title) if char in point_title)
            if score > best_score:
                best, best_score = point, score
    return best


async def repair_learning_content(db: AsyncSession) -> dict:
    """一次性治理：清正文、回填知识点、标记无法回填的旧任务。"""
    resources = (await db.scalars(select(LearningResource))).all()
    resources_fixed = 0
    for resource in resources:
        if not find_forbidden_phrases(resource.body_markdown or ""):
            continue
        cleaned = clean_stage_markdown(resource.body_markdown or "")
        if cleaned != resource.body_markdown:
            resource.body_markdown = cleaned
            resources_fixed += 1

    published = [item for item in resources if item.status == "PUBLISHED"]
    tasks = (await db.scalars(select(StudyPlanTask))).all()
    backfilled = 0
    marked = 0
    for task in tasks:
        task.title = sanitize_legacy_text(task.title) or task.title
        # description 是 NOT NULL 历史字段：清理后为空必须保留空串，不能写 None
        task.description = sanitize_legacy_text(task.description or "")
        if task.key_points:
            cleaned_points = [
                sanitize_legacy_text(point)
                for point in task.key_points
                if sanitize_legacy_text(point)
            ]
            task.key_points = cleaned_points
            continue

        point = _match_point(task, published)
        if point:
            task.summary = point["summary"]
            task.key_points = point["key_points"]
            task.exercises = point["exercises"]
            task.category = point["category"]
            task.source_hint = point["source_hint"]
            backfilled += 1
            continue

        notice = sanitize_legacy_text(task.summary or "") or REBUILD_NOTICE
        if task.summary != notice:
            task.summary = notice
            marked += 1

    await db.commit()
    audit = await audit_learning_content(db)
    logger.info(
        "学习内容治理完成 resources_fixed=%s tasks_backfilled=%s tasks_marked=%s",
        resources_fixed,
        backfilled,
        marked,
    )
    return {
        "resources_fixed": resources_fixed,
        "tasks_backfilled": backfilled,
        "tasks_marked": marked,
        "audit": audit.as_dict(),
    }


__all__ = [
    "REBUILD_NOTICE",
    "ContentAudit",
    "audit_learning_content",
    "clean_stage_markdown",
    "repair_learning_content",
]
