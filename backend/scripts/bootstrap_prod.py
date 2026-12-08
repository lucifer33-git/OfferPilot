"""生产初始化：迁移 → 四类数据导入 → 学习资源发布 → 管理员绑定 → 摘要。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts/bootstrap_prod.py
    .venv\\Scripts\\python.exe scripts/bootstrap_prod.py --verify
    .venv\\Scripts\\python.exe scripts/bootstrap_prod.py --reset
    .venv\\Scripts\\python.exe scripts/bootstrap_prod.py --reset --reset-learning

口径与安全边界：
- 幂等：重复执行不会重复插入；已发布资源不会被改回草稿；
- `--reset` 只清空岗位样本、岗位统计、技术前沿三类数据；
- `--reset-learning` 是独立开关，只有显式传入才清空学习资源与审计；
- 不创建、不删除任何账号；管理员只由 `ADMIN_BOOTSTRAP_STUDENT_IDS` 决定；
- `--verify` 只读校验，不执行迁移、不写库。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
# .env / alembic.ini / data 都按 backend 根目录解析
os.chdir(BACKEND_ROOT)
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from alembic.config import Config  # noqa: E402
from sqlalchemy import delete, func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from alembic import command  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal, dispose_db  # noqa: E402
from app.learning import importer  # noqa: E402
from app.models import (  # noqa: E402
    Company,
    Job,
    JobMajor,
    JobMarketStat,
    JobSkill,
    JobSkillProfile,
    LearningResource,
    LearningResourceAudit,
    TechFrontierRepo,
    User,
    UserRole,
)
from app.services import admin as admin_service  # noqa: E402
from scripts.import_job_skill_profiles import (  # noqa: E402
    DEFAULT_FILE as DEFAULT_PROFILES_FILE,
)
from scripts.import_job_skill_profiles import (  # noqa: E402
    import_profiles,
    load_profiles,
)
from scripts.import_jobs_samples import (  # noqa: E402
    DEFAULT_FILE as DEFAULT_JOBS_CSV,
)
from scripts.import_jobs_samples import import_rows as import_job_rows  # noqa: E402
from scripts.import_jobs_samples import load_rows as load_job_rows  # noqa: E402
from scripts.import_market_stats import build_rows as build_market_rows  # noqa: E402
from scripts.import_market_stats import import_rows as import_market_rows  # noqa: E402
from scripts.tech_frontier.common import DEFAULT_STUB_FILE, load_json_file  # noqa: E402
from scripts.tech_frontier.importer import import_document  # noqa: E402
from scripts.verify_prod_data import (  # noqa: E402
    DEFAULT_LEARNING_DIR,
    DEFAULT_TECH_LIMIT,
    run_verification,
)

RESET_TABLES = (JobSkill, JobMajor, Job, Company, JobMarketStat, TechFrontierRepo)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else BACKEND_ROOT / path


def run_migration() -> None:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(config, "head")


async def _count(session: AsyncSession, model: type) -> int:
    return int((await session.scalar(select(func.count()).select_from(model))) or 0)


async def count_tables(session: AsyncSession) -> dict[str, int]:
    return {
        "learning_total": await _count(session, LearningResource),
        "learning_published": int(
            (
                await session.scalar(
                    select(func.count())
                    .select_from(LearningResource)
                    .where(LearningResource.status == "PUBLISHED")
                )
            )
            or 0
        ),
        "jobs": await _count(session, Job),
        "companies": await _count(session, Company),
        "market_stats": await _count(session, JobMarketStat),
        "tech_frontier": await _count(session, TechFrontierRepo),
        "job_skill_profiles": await _count(session, JobSkillProfile),
        "users": await _count(session, User),
        "admins": int(
            (
                await session.scalar(
                    select(func.count())
                    .select_from(User)
                    .where(User.role.in_(UserRole.ADMIN_ROLES))
                )
            )
            or 0
        ),
    }


async def reset_content(session: AsyncSession) -> dict[str, int]:
    """清空岗位样本、岗位统计、技术前沿；保留学习资源与账号。"""
    deleted: dict[str, int] = {}
    for model in RESET_TABLES:
        result = await session.execute(delete(model))
        deleted[model.__tablename__] = result.rowcount or 0
    await session.commit()
    return deleted


async def reset_learning(session: AsyncSession) -> dict[str, int]:
    """清空学习资源与审计；必须由 `--reset-learning` 显式触发。"""
    audits = await session.execute(delete(LearningResourceAudit))
    resources = await session.execute(delete(LearningResource))
    await session.commit()
    return {
        "learning_resource_audits": audits.rowcount or 0,
        "learning_resources": resources.rowcount or 0,
    }


async def publish_seed_resources(
    session: AsyncSession, slugs: list[str]
) -> dict[str, Any]:
    """只把种子资源中的 DRAFT 改为 PUBLISHED，已发布/已归档不动。"""
    if not slugs:
        return {"published_now": 0, "already_published": 0, "archived_kept": 0}
    resources = list(
        (
            await session.scalars(
                select(LearningResource)
                .where(LearningResource.slug.in_(slugs))
                .order_by(LearningResource.slug)
            )
        ).all()
    )
    published_now = 0
    for resource in resources:
        if resource.status != "DRAFT":
            continue
        resource.status = "PUBLISHED"
        session.add(
            LearningResourceAudit(
                resource_id=resource.id,
                actor_id=None,
                action="PUBLISH",
                changed_fields=["status"],
                summary="生产初始化批量发布",
            )
        )
        published_now += 1
    already_published = sum(
        1 for item in resources if item.status == "PUBLISHED"
    ) - published_now
    archived_kept = sum(1 for item in resources if item.status == "ARCHIVED")
    await session.commit()
    return {
        "published_now": published_now,
        "already_published": already_published,
        "archived_kept": archived_kept,
    }


async def apply(args: argparse.Namespace) -> dict[str, Any]:
    learning_dir = _resolve(args.learning_dir)
    jobs_csv = _resolve(args.jobs_csv)
    tech_file = _resolve(args.tech_file)
    profiles_file = _resolve(args.profiles_file)

    summary: dict[str, Any] = {
        "mode": "apply",
        "reset": args.reset,
        "reset_learning": args.reset_learning,
        "steps": {},
        "skipped_reasons": [],
    }

    async with SessionLocal() as session:
        if args.reset_learning:
            summary["steps"]["reset_learning"] = await reset_learning(session)
        if args.reset:
            summary["steps"]["reset_content"] = await reset_content(session)

        profiles = load_profiles(profiles_file)
        summary["steps"]["profiles"] = await import_profiles(
            session, profiles, refresh=False
        )

        documents, skipped_files = importer.load_directory(learning_dir)
        learning_result = await importer.upsert_documents(
            session, documents, refresh=False
        )
        publish_result = await publish_seed_resources(
            session, [document.slug for document in documents]
        )
        summary["steps"]["learning"] = {
            "documents_read": len(documents),
            "inserted": learning_result["inserted"],
            "updated": learning_result["updated"],
            "skipped": learning_result["skipped"],
            **publish_result,
            "files_skipped": [str(item) for item in skipped_files],
        }
        if skipped_files:
            summary["skipped_reasons"].append(
                f"学习文档有 {len(skipped_files)} 个文件解析失败，已跳过"
            )
        summary["steps"]["after_learning"] = await count_tables(session)

        job_rows = load_job_rows(jobs_csv)
        summary["steps"]["jobs"] = await import_job_rows(session, job_rows)
        summary["steps"]["after_jobs"] = await count_tables(session)

        _, market_rows = build_market_rows(jobs_csv)
        summary["steps"]["market"] = await import_market_rows(session, market_rows)
        summary["steps"]["after_market"] = await count_tables(session)

        tech_summary = await import_document(
            session,
            load_json_file(tech_file),
            limit=args.tech_limit,
            top_n=settings.tech_frontier_top_n,
            window_days=settings.tech_frontier_window_days,
        )
        summary["steps"]["tech"] = {
            key: tech_summary[key]
            for key in (
                "source",
                "items_read",
                "items_used",
                "truncated",
                "inserted",
                "updated",
                "total_in_db",
            )
        }
        summary["steps"]["after_tech"] = await count_tables(session)
        if tech_summary["truncated"]:
            summary["skipped_reasons"].append(
                f"前沿快照共 {tech_summary['items_read']} 条，按上限只导入 "
                f"{tech_summary['items_used']} 条"
            )

        promoted = await admin_service.ensure_admin_bootstrap(session)
        admin_phones = sorted(settings.admin_bootstrap_phone_set)
        admins = (
            list(
                (
                    await session.scalars(
                        select(User).where(User.phone.in_(admin_phones))
                    )
                ).all()
            )
            if admin_phones
            else []
        )
        summary["steps"]["admin"] = {
            "configured_phones": admin_phones,
            "promoted": promoted,
            "registered_phones": sorted(item.phone for item in admins),
            "missing_phones": sorted(
                set(admin_phones) - {item.phone for item in admins}
            ),
            "non_admin_phones": sorted(
                item.phone
                for item in admins
                if item.role not in UserRole.ADMIN_ROLES
            ),
        }
        if not admin_phones:
            summary["skipped_reasons"].append(
                "ADMIN_BOOTSTRAP_PHONES 未配置，未绑定管理员"
            )
        elif summary["steps"]["admin"]["missing_phones"]:
            summary["skipped_reasons"].append(
                "管理员账号尚未注册："
                + ",".join(summary["steps"]["admin"]["missing_phones"])
            )

        summary["counts"] = await count_tables(session)

    verification = await run_verification(
        learning_dir=learning_dir,
        jobs_csv=jobs_csv,
        tech_file=tech_file,
        profiles_file=profiles_file,
        tech_limit=args.tech_limit,
    )
    summary["verification"] = {
        "ok": verification["ok"],
        "failures": verification["failures"],
    }
    await dispose_db()
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生产初始化（可重复执行）")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="清空岗位样本 / 岗位统计 / 技术前沿（不含学习资源与账号）",
    )
    parser.add_argument(
        "--reset-learning",
        action="store_true",
        help="独立开关：清空学习资源与审计（默认永远不清空）",
    )
    parser.add_argument(
        "--verify", action="store_true", help="只读校验，不迁移、不写库"
    )
    parser.add_argument(
        "--learning-dir", type=Path, default=DEFAULT_LEARNING_DIR, help="学习文档目录"
    )
    parser.add_argument(
        "--jobs-csv", type=Path, default=DEFAULT_JOBS_CSV, help="岗位样本 CSV"
    )
    parser.add_argument(
        "--profiles-file",
        type=Path,
        default=DEFAULT_PROFILES_FILE,
        help="岗位-技能映射 JSON",
    )
    parser.add_argument(
        "--tech-file", type=Path, default=DEFAULT_STUB_FILE, help="技术前沿快照 JSON"
    )
    parser.add_argument(
        "--tech-limit", type=int, default=DEFAULT_TECH_LIMIT, help="前沿仓库导入上限"
    )
    args = parser.parse_args(argv)

    if args.tech_limit < 1:
        print("--tech-limit 必须 ≥ 1")
        return 2
    if args.verify and (args.reset or args.reset_learning):
        print("--verify 不能与 --reset / --reset-learning 同时使用")
        return 2

    try:
        if args.verify:
            verification = asyncio.run(
                run_verification(
                    learning_dir=_resolve(args.learning_dir),
                    jobs_csv=_resolve(args.jobs_csv),
                    tech_file=_resolve(args.tech_file),
                    profiles_file=_resolve(args.profiles_file),
                    tech_limit=args.tech_limit,
                )
            )
            print(json.dumps(verification, ensure_ascii=False, indent=2))
            return 0 if verification["ok"] else 1

        run_migration()
        summary = asyncio.run(apply(args))
    except Exception as exc:  # noqa: BLE001 初始化失败要给出非零退出码与可读原因
        print(
            json.dumps(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["verification"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
