"""学习资源导入：index.json / 目录 front-matter / 管理端批量上传。

口径：
- `data/learning/` 只是首次种子；默认只插入不存在的 slug，不覆盖后台编辑；
- `refresh=True` 才按文档内容更新已有资源；
- 单个文件失败只产生可读 skip，不中断其他文件；
- 分类按方向划分：求职方向两类 + 公共课四个方向。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.content_rules import find_forbidden_phrases
from app.learning.frontmatter import FrontMatterError, parse_markdown
from app.learning.taxonomy import normalize_tags
from app.models import (
    LEARNING_CATEGORIES,
    LEARNING_DIFFICULTIES,
    LEARNING_STATUSES,
    LearningResource,
    LearningResourceAudit,
)

DEFAULT_STATUS = "DRAFT"
DEFAULT_DIFFICULTY = "BEGINNER"
DEFAULT_MINUTES = 30
MAX_BODY_CHARS = 200_000

# 兼容种子文档里使用的中文分类名与字段别名
CATEGORY_ALIASES = {
    "计算机类": "COMPUTER",
    "计算机": "COMPUTER",
    "金融/财会类": "FINANCE_ACCOUNTING",
    "金融财会类": "FINANCE_ACCOUNTING",
    "金融类": "FINANCE_ACCOUNTING",
    "财会类": "FINANCE_ACCOUNTING",
    "英语语法": "ENGLISH_GRAMMAR",
    "英语": "ENGLISH_GRAMMAR",
    "高等数学": "MATH_CALCULUS",
    "高数": "MATH_CALCULUS",
    "微积分": "MATH_CALCULUS",
    "线性代数": "MATH_LINEAR_ALGEBRA",
    "线代": "MATH_LINEAR_ALGEBRA",
    "概率论与数理统计": "MATH_PROB_STATS",
    "概率论": "MATH_PROB_STATS",
    "概率统计": "MATH_PROB_STATS",
}


@dataclass
class LearningDocument:
    slug: str
    title: str
    category: str
    body_markdown: str
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    audience: list[str] = field(default_factory=list)
    difficulty: str = DEFAULT_DIFFICULTY
    estimated_minutes: int = DEFAULT_MINUTES
    status: str = DEFAULT_STATUS
    sort_weight: int = 0


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [part.strip() for part in re.split(r"[,，|]", str(value)) if part.strip()]


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _first_heading(body: str) -> str:
    match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def _summary_from_body(body: str) -> str:
    text = re.sub(r"`{1,3}", "", body)
    text = re.sub(r"[#>*_\[\]()\-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:120]


# 供 URL 参考导入复用
summary_from_body = _summary_from_body


def build_document(
    meta: dict[str, Any], body: str, *, fallback_slug: str = ""
) -> LearningDocument:
    slug = str(meta.get("id") or meta.get("slug") or fallback_slug).strip()
    if not slug:
        raise ValueError("缺少资源 id / slug")
    title = str(meta.get("title") or _first_heading(body)).strip()
    if not title:
        raise ValueError("缺少标题（front-matter title 或正文一级标题）")

    category = str(meta.get("category") or "").strip()
    category = CATEGORY_ALIASES.get(category, category.upper())
    if category not in LEARNING_CATEGORIES:
        raise ValueError(
            f"分类非法：{category or '空'}；仅允许 {', '.join(LEARNING_CATEGORIES)}"
        )

    difficulty = str(
        meta.get("difficulty") or meta.get("level") or DEFAULT_DIFFICULTY
    ).strip().upper()
    if difficulty not in LEARNING_DIFFICULTIES:
        raise ValueError(f"难度非法：{difficulty}")

    status = str(meta.get("status") or DEFAULT_STATUS).strip().upper()
    if status not in LEARNING_STATUSES:
        raise ValueError(f"状态非法：{status}")

    minutes_value = meta.get("estimated_minutes") or meta.get("minutes")

    body = body.strip()
    if not body:
        raise ValueError("正文为空")
    if len(body) > MAX_BODY_CHARS:
        raise ValueError(f"正文超过 {MAX_BODY_CHARS} 字符上限")

    # 学习资源必须是知识点结构：拒绝“阶段 N / X 小时 / 第 N 周”式目录
    forbidden = find_forbidden_phrases(body)
    if forbidden:
        raise ValueError(
            "正文包含阶段/时长表述，请改写为知识点结构："
            + "、".join(forbidden[:5])
        )

    return LearningDocument(
        slug=slug[:64],
        title=title[:160],
        category=category,
        body_markdown=body,
        summary=str(meta.get("summary") or _summary_from_body(body))[:300],
        tags=normalize_tags(_as_list(meta.get("tags")))[:10],
        audience=_as_list(meta.get("audience"))[:8],
        difficulty=difficulty,
        estimated_minutes=max(
            1, min(_as_int(minutes_value, DEFAULT_MINUTES), 1000)
        ),
        status=status,
        sort_weight=_as_int(meta.get("sort_weight"), 0),
    )


def load_index(path: Path) -> tuple[list[LearningDocument], list[dict[str, str]]]:
    """读取 index.json；返回 (文档列表, skip 记录)。"""
    documents: list[LearningDocument] = []
    skipped: list[dict[str, str]] = []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [], [{"file": str(path), "reason": f"index.json 读取失败：{exc}"}]

    resources = payload.get("resources") if isinstance(payload, dict) else payload
    if not isinstance(resources, list):
        return [], [{"file": str(path), "reason": "index.json 缺少 resources 数组"}]

    for entry in resources:
        if not isinstance(entry, dict):
            skipped.append({"file": str(path), "reason": "resources 项不是对象"})
            continue
        name = str(entry.get("file") or "").strip()
        if not name:
            skipped.append({"file": str(path), "reason": "缺少 file 字段"})
            continue
        file_path = path.parent / name
        try:
            text = file_path.read_text(encoding="utf-8")
        except OSError as exc:
            skipped.append({"file": name, "reason": f"读取失败：{exc}"})
            continue
        try:
            meta, body = parse_markdown(text)
            # index 元数据优先于文件 front-matter，正文始终来自文件
            merged = {**meta, **{key: value for key, value in entry.items() if key != "file"}}
            documents.append(build_document(merged, body, fallback_slug=file_path.stem))
        except (FrontMatterError, ValueError) as exc:
            skipped.append({"file": name, "reason": str(exc)})

    return documents, skipped


def load_directory(path: Path) -> tuple[list[LearningDocument], list[dict[str, str]]]:
    """扫描目录下所有 .md，读取 front-matter；无 front-matter 时用文件名/一级标题兜底。"""
    documents: list[LearningDocument] = []
    skipped: list[dict[str, str]] = []
    for file_path in sorted(path.glob("*.md")):
        try:
            text = file_path.read_text(encoding="utf-8")
            meta, body = parse_markdown(text)
            documents.append(build_document(meta, body, fallback_slug=file_path.stem))
        except (OSError, FrontMatterError, ValueError) as exc:
            skipped.append({"file": file_path.name, "reason": str(exc)})
    return documents, skipped


def document_from_text(text: str, *, fallback_slug: str = "") -> LearningDocument:
    meta, body = parse_markdown(text)
    return build_document(meta, body, fallback_slug=fallback_slug)


def _changed_fields(resource: LearningResource, document: LearningDocument) -> list[str]:
    fields = (
        "title",
        "category",
        "summary",
        "tags",
        "audience",
        "difficulty",
        "estimated_minutes",
        "body_markdown",
        "status",
        "sort_weight",
    )
    return [
        name
        for name in fields
        if getattr(resource, name) != getattr(document, name)
    ]


async def upsert_documents(
    db: AsyncSession,
    documents: list[LearningDocument],
    *,
    refresh: bool = False,
    actor_id: str | None = None,
) -> dict[str, Any]:
    """按 slug 幂等写入；refresh=False 时跳过已有资源（以库为准）。"""
    if not documents:
        return {"inserted": 0, "updated": 0, "skipped": 0, "items": []}

    slugs = [document.slug for document in documents]
    existing = {
        row.slug: row
        for row in (
            await db.scalars(select(LearningResource).where(LearningResource.slug.in_(slugs)))
        ).all()
    }

    inserted = 0
    updated = 0
    skipped = 0
    items: list[dict[str, str]] = []
    for document in documents:
        resource = existing.get(document.slug)
        if resource is None:
            resource = LearningResource(
                slug=document.slug,
                title=document.title,
                category=document.category,
                summary=document.summary,
                tags=document.tags,
                audience=document.audience,
                difficulty=document.difficulty,
                estimated_minutes=document.estimated_minutes,
                body_markdown=document.body_markdown,
                status=document.status,
                sort_weight=document.sort_weight,
                source_type="SEED",
                created_by=actor_id,
            )
            db.add(resource)
            inserted += 1
            items.append({"slug": document.slug, "result": "inserted"})
            continue

        if not refresh:
            skipped += 1
            items.append({"slug": document.slug, "result": "skipped-existing"})
            continue

        changed = _changed_fields(resource, document)
        if not changed:
            skipped += 1
            items.append({"slug": document.slug, "result": "unchanged"})
            continue
        resource.title = document.title
        resource.category = document.category
        resource.summary = document.summary
        resource.tags = document.tags
        resource.audience = document.audience
        resource.difficulty = document.difficulty
        resource.estimated_minutes = document.estimated_minutes
        resource.body_markdown = document.body_markdown
        resource.status = document.status
        resource.sort_weight = document.sort_weight
        updated += 1
        items.append({"slug": document.slug, "result": "updated"})

    await db.flush()
    # 逐条写审计：脚本批量导入时 actor 为空，管理端导入时记录操作人
    for document in documents:
        resource = existing.get(document.slug)
        if resource is None:
            created = await db.scalar(
                select(LearningResource).where(LearningResource.slug == document.slug)
            )
            if created is None:
                continue
            action = "IMPORT"
            changed = ["created"]
        else:
            action = "IMPORT"
            changed = _changed_fields(resource, document) if refresh else []
        if not changed:
            continue
        db.add(
            LearningResourceAudit(
                resource_id=resource.id if resource is not None else created.id,
                actor_id=actor_id,
                action=action,
                changed_fields=changed,
                summary=f"批量导入 {document.slug}",
            )
        )

    await db.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped, "items": items}


__all__ = [
    "LearningDocument",
    "build_document",
    "document_from_text",
    "load_directory",
    "load_index",
    "summary_from_body",
    "upsert_documents",
]
