"""导入岗位-技能映射种子（按 role_key 幂等）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts/import_job_skill_profiles.py
    .venv\\Scripts\\python.exe scripts/import_job_skill_profiles.py --refresh

口径：
- 默认只插入缺失的 role_key；已存在的映射以数据库为准，不覆盖后台维护结果；
- `--refresh` 才按种子文件更新已有映射；
- 导入前统一做标签别名归一，与学习资源使用同一套词表。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.learning.taxonomy import normalize_tags  # noqa: E402
from app.models import JOB_PROFILE_CATEGORIES, JobSkillProfile  # noqa: E402

DEFAULT_FILE = BACKEND_ROOT / "data" / "job_skill_profiles.json"
PROFILE_STATUSES = ("ACTIVE", "DISABLED")


def _as_text_list(value: Any, *, field: str, limit: int, max_length: int) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field} 必须是数组")
    items = normalize_tags([str(item) for item in value])
    if len(items) > limit:
        raise ValueError(f"{field} 最多 {limit} 项")
    if any(len(item) > max_length for item in items):
        raise ValueError(f"{field} 单项最多 {max_length} 字符")
    return items


def normalize_entry(entry: dict[str, Any]) -> dict[str, Any]:
    role_key = str(entry.get("role_key") or "").strip()
    if not role_key or len(role_key) > 32:
        raise ValueError("role_key 必填且最多 32 字符")
    role_name = str(entry.get("role_name") or "").strip()
    if not role_name or len(role_name) > 64:
        raise ValueError(f"{role_key}: role_name 必填且最多 64 字符")
    category = str(entry.get("category") or "").strip().upper()
    if category not in JOB_PROFILE_CATEGORIES:
        raise ValueError(
            f"{role_key}: category 非法，仅允许 {', '.join(JOB_PROFILE_CATEGORIES)}"
        )
    status = str(entry.get("status") or "ACTIVE").strip().upper()
    if status not in PROFILE_STATUSES:
        raise ValueError(f"{role_key}: status 非法，仅允许 {', '.join(PROFILE_STATUSES)}")
    try:
        sort_weight = int(entry.get("sort_weight") or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{role_key}: sort_weight 必须是整数") from exc
    return {
        "role_key": role_key,
        "role_name": role_name,
        "category": category,
        "aliases": _as_text_list(
            entry.get("aliases"), field="aliases", limit=20, max_length=64
        ),
        "skills": _as_text_list(
            entry.get("skills"), field="skills", limit=30, max_length=64
        ),
        "fallback_tags": _as_text_list(
            entry.get("fallback_tags"), field="fallback_tags", limit=20, max_length=64
        ),
        "status": status,
        "sort_weight": sort_weight,
    }


def load_profiles(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("profiles") if isinstance(payload, dict) else payload
    if not isinstance(entries, list):
        raise ValueError("映射文件缺少 profiles 数组")
    profiles = [normalize_entry(entry) for entry in entries if isinstance(entry, dict)]
    keys = [item["role_key"] for item in profiles]
    if len(keys) != len(set(keys)):
        raise ValueError("映射文件存在重复 role_key")
    return profiles


async def import_profiles(
    db: AsyncSession, profiles: list[dict[str, Any]], *, refresh: bool = False
) -> dict[str, Any]:
    if not profiles:
        return {"inserted": 0, "updated": 0, "skipped": 0, "total_in_db": 0}
    keys = [item["role_key"] for item in profiles]
    existing = {
        row.role_key: row
        for row in (
            await db.scalars(
                select(JobSkillProfile).where(JobSkillProfile.role_key.in_(keys))
            )
        ).all()
    }
    inserted = updated = skipped = 0
    for item in profiles:
        profile = existing.get(item["role_key"])
        if profile is None:
            db.add(JobSkillProfile(**item))
            inserted += 1
            continue
        if not refresh:
            skipped += 1
            continue
        for field, value in item.items():
            if field != "role_key":
                setattr(profile, field, value)
        updated += 1
    await db.commit()
    total = int(
        (await db.scalar(select(func.count()).select_from(JobSkillProfile))) or 0
    )
    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "total_in_db": total,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="导入岗位-技能映射（幂等）")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="映射 JSON")
    parser.add_argument(
        "--refresh", action="store_true", help="按种子文件更新已存在的映射"
    )
    args = parser.parse_args(argv)

    try:
        profiles = load_profiles(args.file)
        result = asyncio.run(_run(profiles, refresh=args.refresh))
    except Exception as exc:  # noqa: BLE001 脚本失败要给出非零退出码
        print(
            json.dumps(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                ensure_ascii=False,
            )
        )
        return 2
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


async def _run(profiles: list[dict[str, Any]], *, refresh: bool) -> dict[str, Any]:
    async with SessionLocal() as session:
        return await import_profiles(session, profiles, refresh=refresh)


if __name__ == "__main__":
    raise SystemExit(main())
