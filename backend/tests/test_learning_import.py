"""学习资源导入器：index / 目录 / front-matter / 幂等 / 分类校验。"""

from __future__ import annotations

import json

import pytest
from sqlalchemy import func, select

from app.learning import importer
from app.learning.frontmatter import FrontMatterError, parse_markdown
from app.models import LearningResource


def test_parse_front_matter_lists_and_scalars():
    text = """---
id: demo
title: 演示资源
category: COMPUTER
tags: [Python, SQL]
audience:
  - 实习
  - 应届
estimated_minutes: 45
---

# 正文
"""
    meta, body = parse_markdown(text)
    assert meta["id"] == "demo"
    assert meta["tags"] == ["Python", "SQL"]
    assert meta["audience"] == ["实习", "应届"]
    assert meta["estimated_minutes"] == 45
    assert body == "# 正文"


def test_front_matter_without_end_marker_is_readable_error():
    with pytest.raises(FrontMatterError):
        parse_markdown("---\ntitle: 缺少结束\n正文")


def test_build_document_rejects_unknown_category():
    with pytest.raises(ValueError, match="分类非法"):
        importer.build_document(
            {"id": "x", "title": "x", "category": "OTHER"}, "# x"
        )


def test_build_document_supports_chinese_category_and_aliases():
    document = importer.build_document(
        {
            "id": "alias-demo",
            "title": "别名资源",
            "category": "金融/财会类",
            "level": "ADVANCED",
            "minutes": 40,
        },
        "# 正文",
    )
    assert document.category == "FINANCE_ACCOUNTING"
    assert document.difficulty == "ADVANCED"
    assert document.estimated_minutes == 40


@pytest.mark.asyncio
async def test_index_import_is_idempotent_and_refresh_updates(tmp_path, session_factory):
    (tmp_path / "demo.md").write_text("# 演示\n\n旧正文\n", encoding="utf-8")
    index = {
        "version": 1,
        "resources": [
            {
                "id": "demo",
                "file": "demo.md",
                "title": "演示资源",
                "category": "COMPUTER",
                "tags": ["Python"],
                "audience": ["实习"],
                "difficulty": "BEGINNER",
                "estimated_minutes": 30,
                "status": "PUBLISHED",
                "sort_weight": 10,
            }
        ],
    }
    (tmp_path / "index.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8"
    )

    documents, skipped = importer.load_index(tmp_path / "index.json")
    assert skipped == []
    assert len(documents) == 1

    async with session_factory() as session:
        first = await importer.upsert_documents(session, documents)
    assert first["inserted"] == 1

    async with session_factory() as session:
        second = await importer.upsert_documents(session, documents)
    assert second["inserted"] == 0
    assert second["skipped"] == 1

    # 运营在后台改过正文：默认重跑不能覆盖
    async with session_factory() as session:
        resource = await session.scalar(
            select(LearningResource).where(LearningResource.slug == "demo")
        )
        resource.body_markdown = "# 演示\n\n后台编辑后的正文\n"
        await session.commit()

    async with session_factory() as session:
        third = await importer.upsert_documents(session, documents)
    assert third["skipped"] == 1

    async with session_factory() as session:
        resource = await session.scalar(
            select(LearningResource).where(LearningResource.slug == "demo")
        )
        assert resource.body_markdown == "# 演示\n\n后台编辑后的正文\n"

    # --refresh 才按文件更新
    async with session_factory() as session:
        refreshed = await importer.upsert_documents(session, documents, refresh=True)
    assert refreshed["updated"] == 1
    async with session_factory() as session:
        resource = await session.scalar(
            select(LearningResource).where(LearningResource.slug == "demo")
        )
        assert "旧正文" in resource.body_markdown


@pytest.mark.asyncio
async def test_directory_import_reads_front_matter_and_skips_bad_file(tmp_path, session_factory):
    (tmp_path / "good.md").write_text(
        """---
id: good
title: 好文件
category: FINANCE_ACCOUNTING
tags: [会计]
status: DRAFT
---

正文
""",
        encoding="utf-8",
    )
    (tmp_path / "bad.md").write_text(
        """---
id: bad
title: 坏分类
category: NOT_ALLOWED
---

正文
""",
        encoding="utf-8",
    )

    documents, skipped = importer.load_directory(tmp_path)
    assert [doc.slug for doc in documents] == ["good"]
    assert skipped and skipped[0]["file"] == "bad.md"
    assert "分类非法" in skipped[0]["reason"]

    async with session_factory() as session:
        result = await importer.upsert_documents(session, documents)
    assert result["inserted"] == 1


@pytest.mark.asyncio
async def test_upsert_writes_audit_rows(tmp_path, session_factory):
    from app.models import LearningResourceAudit

    documents, _ = importer.load_index(
        _write_index(tmp_path, "audited", category="COMPUTER")
    )
    async with session_factory() as session:
        await importer.upsert_documents(session, documents, actor_id=None)
    async with session_factory() as session:
        count = await session.scalar(select(func.count()).select_from(LearningResourceAudit))
    assert count == 1


def _write_index(tmp_path, slug: str, *, category: str):
    (tmp_path / f"{slug}.md").write_text("# 标题\n\n正文\n", encoding="utf-8")
    payload = {
        "resources": [
            {
                "id": slug,
                "file": f"{slug}.md",
                "title": "标题",
                "category": category,
                "status": "DRAFT",
            }
        ]
    }
    path = tmp_path / "index.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path
