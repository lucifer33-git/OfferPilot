"""核对生产库的四类初始化数据与管理员账号（只读，不写库）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts/verify_prod_data.py
    .venv\\Scripts\\python.exe scripts/bootstrap_prod.py --verify

口径：
- 期望条数从源数据（学习目录、岗位 CSV、前沿快照）实时推导，不写死数字；
- 任一校验失败返回退出码 1；读取/解析异常返回退出码 2；
- 默认要求 `ADMIN_BOOTSTRAP_STUDENT_IDS` 已配置且对应账号已注册为 ADMIN。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal, dispose_db  # noqa: E402
from app.learning import importer  # noqa: E402
from app.models import (  # noqa: E402
    Company,
    Job,
    JobMarketStat,
    JobSkillProfile,
    LearningResource,
    TechFrontierRepo,
    User,
    UserRole,
)
from scripts.import_job_skill_profiles import (  # noqa: E402
    DEFAULT_FILE as DEFAULT_PROFILES_FILE,
)
from scripts.import_job_skill_profiles import load_profiles  # noqa: E402
from scripts.import_jobs_samples import DEFAULT_FILE as DEFAULT_JOBS_CSV  # noqa: E402
from scripts.import_jobs_samples import load_rows as load_job_rows  # noqa: E402
from scripts.import_market_stats import build_rows as build_market_rows  # noqa: E402
from scripts.tech_frontier.common import (  # noqa: E402
    DEFAULT_STUB_FILE,
    load_json_file,
    normalize_document,
)

DEFAULT_LEARNING_DIR = BACKEND_ROOT / settings.learning_import_dir
DEFAULT_TECH_LIMIT = 100
# 演示/测试账号的手机号段：初始化脚本不允许把它们带进生产库
DEMO_PHONES = ("13800000000", "13900000001", "13900000002", "13900000003", "13900000004")


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else BACKEND_ROOT / path


def _check(
    checks: list[dict[str, Any]],
    name: str,
    expected: Any,
    actual: Any,
    *,
    detail: str = "",
) -> None:
    checks.append(
        {
            "name": name,
            "expected": expected,
            "actual": actual,
            "ok": expected == actual if expected is not None else bool(actual),
            "detail": detail,
        }
    )


async def collect_counts(
    session: AsyncSession,
    *,
    learning_dir: Path,
    jobs_csv: Path,
    tech_file: Path,
    profiles_file: Path = DEFAULT_PROFILES_FILE,
    tech_limit: int = DEFAULT_TECH_LIMIT,
) -> dict[str, Any]:
    """读取源数据与库内条数，返回可供校验/展示的原始统计。"""
    learning_dir = _resolve(learning_dir)
    jobs_csv = _resolve(jobs_csv)
    tech_file = _resolve(tech_file)
    profiles_file = _resolve(profiles_file)

    documents, learning_skipped = importer.load_directory(learning_dir)
    expected_slugs = sorted(document.slug for document in documents)

    resources = (
        await session.scalars(
            select(LearningResource).where(LearningResource.slug.in_(expected_slugs))
        )
    ).all()
    learning_all = list(await session.scalars(select(LearningResource)))

    job_rows = load_job_rows(jobs_csv)
    market_date, market_expected_rows = build_market_rows(jobs_csv)
    profiles = load_profiles(profiles_file)
    profile_keys = [item["role_key"] for item in profiles]
    profile_rows = (
        list(
            (
                await session.scalars(
                    select(JobSkillProfile).where(
                        JobSkillProfile.role_key.in_(profile_keys)
                    )
                )
            ).all()
        )
        if profile_keys
        else []
    )
    profiles_total = int(
        (await session.scalar(select(func.count()).select_from(JobSkillProfile)))
        or 0
    )

    tech_document = load_json_file(tech_file)
    tech_rows, tech_collected_at, tech_source, tech_raw_total = normalize_document(
        tech_document, limit=tech_limit
    )

    job_total = int(
        (await session.scalar(select(func.count()).select_from(Job))) or 0
    )
    company_total = int(
        (await session.scalar(select(func.count()).select_from(Company))) or 0
    )
    market_stats = (
        await session.scalars(
            select(JobMarketStat).where(JobMarketStat.stat_date == market_date)
        )
    ).all()
    tech_total = int(
        (await session.scalar(select(func.count()).select_from(TechFrontierRepo))) or 0
    )

    admin_phones = sorted(settings.admin_bootstrap_phone_set)
    admin_users = (
        await session.scalars(select(User).where(User.phone.in_(admin_phones)))
    ).all() if admin_phones else []
    demo_total = int(
        (
            await session.scalar(
                select(func.count()).select_from(User).where(User.phone.in_(DEMO_PHONES))
            )
        )
        or 0
    )

    return {
        "learning": {
            "expected_documents": len(documents),
            "expected_slugs": expected_slugs,
            "skipped_files": [str(item) for item in learning_skipped],
            "total": len(learning_all),
            "seed_total": len(resources),
            "published": sum(1 for item in resources if item.status == "PUBLISHED"),
            "draft": sorted(item.slug for item in resources if item.status == "DRAFT"),
            "archived": sorted(item.slug for item in resources if item.status == "ARCHIVED"),
            "empty_body": sorted(
                item.slug for item in resources if not (item.body_markdown or "").strip()
            ),
        },
        "jobs": {
            "expected_rows": len(job_rows),
            "total": job_total,
            "published": int(
                (
                    await session.scalar(
                        select(func.count()).select_from(Job).where(Job.status == "PUBLISHED")
                    )
                )
                or 0
            ),
            "expected_companies": len(
                {(row["company"].strip() or "未知企业") for row in job_rows}
            ),
            "companies": company_total,
        },
        "market": {
            "stat_date": market_date.isoformat(),
            "expected_rows": len(market_expected_rows),
            "rows": len(market_stats),
            "expected_dimensions": dict(
                sorted(Counter(item["dimension"] for item in market_expected_rows).items())
            ),
            "actual_dimensions": dict(
                sorted(Counter(item.dimension for item in market_stats).items())
            ),
            "city_sample_size": sum(
                item.job_count for item in market_stats if item.dimension == "CITY"
            ),
            "expected_sample_size": sum(
                item["job_count"] for item in market_expected_rows if item["dimension"] == "CITY"
            ),
        },
        "tech": {
            "expected_rows": len(tech_rows),
            "total": tech_total,
            "source": tech_source,
            "raw_total": tech_raw_total,
            "truncated": len(tech_rows) < tech_raw_total,
            "collected_at": tech_collected_at.isoformat(),
        },
        "profiles": {
            "expected": len(profiles),
            "expected_keys": sorted(profile_keys),
            "seeded": len(profile_rows),
            "active": sum(1 for row in profile_rows if row.status == "ACTIVE"),
            "total": profiles_total,
            "missing_keys": sorted(
                set(profile_keys) - {row.role_key for row in profile_rows}
            ),
            "inactive_keys": sorted(
                row.role_key for row in profile_rows if row.status != "ACTIVE"
            ),
        },
        "admin": {
            "configured_phones": admin_phones,
            "registered_phones": sorted(item.phone for item in admin_users),
            "missing_phones": sorted(
                set(admin_phones) - {item.phone for item in admin_users}
            ),
            "non_admin_phones": sorted(
                item.phone
                for item in admin_users
                if item.role not in UserRole.ADMIN_ROLES
            ),
        },
        "users": {
            "total": int(
                (await session.scalar(select(func.count()).select_from(User))) or 0
            ),
            "demo_accounts": demo_total,
        },
    }


def evaluate(counts: dict[str, Any]) -> dict[str, Any]:
    """把原始统计转成逐项校验结果。"""
    checks: list[dict[str, Any]] = []
    learning = counts["learning"]
    jobs = counts["jobs"]
    market = counts["market"]
    tech = counts["tech"]
    profiles = counts["profiles"]
    admin = counts["admin"]

    _check(
        checks,
        "learning.seed_total",
        learning["expected_documents"],
        learning["seed_total"],
        detail="只核对种子 slug；URL 导入/后台新增资源不计入",
    )
    _check(checks, "learning.published", learning["expected_documents"], learning["published"])
    _check(checks, "learning.no_draft", 0, len(learning["draft"]))
    _check(checks, "learning.non_empty_body", 0, len(learning["empty_body"]))
    _check(checks, "jobs.total", jobs["expected_rows"], jobs["total"])
    _check(checks, "jobs.published", jobs["expected_rows"], jobs["published"])
    _check(checks, "companies.total", jobs["expected_companies"], jobs["companies"])
    _check(checks, "market.rows", market["expected_rows"], market["rows"])
    _check(checks, "market.dimensions", market["expected_dimensions"], market["actual_dimensions"])
    _check(checks, "market.sample_size", market["expected_sample_size"], market["city_sample_size"])
    _check(checks, "tech.total", tech["expected_rows"], tech["total"])
    _check(
        checks,
        "profiles.seeded",
        profiles["expected"],
        profiles["seeded"],
        detail="按 role_key 核对种子映射；后台新增映射不计入",
    )
    _check(checks, "profiles.active", profiles["expected"], profiles["active"])
    _check(checks, "admin.configured", True, bool(admin["configured_ids"]))
    _check(checks, "admin.registered", True, not admin["missing_ids"])
    _check(checks, "admin.role", True, not admin["non_admin_ids"])
    _check(checks, "users.no_demo_accounts", 0, counts["users"]["demo_accounts"])

    failures = [item for item in checks if not item["ok"]]
    return {
        "ok": not failures,
        "checks": checks,
        "failures": failures,
        "counts": counts,
    }


async def run_verification(
    *,
    learning_dir: Path = DEFAULT_LEARNING_DIR,
    jobs_csv: Path = DEFAULT_JOBS_CSV,
    tech_file: Path = DEFAULT_STUB_FILE,
    profiles_file: Path = DEFAULT_PROFILES_FILE,
    tech_limit: int = DEFAULT_TECH_LIMIT,
) -> dict[str, Any]:
    async with SessionLocal() as session:
        counts = await collect_counts(
            session,
            learning_dir=learning_dir,
            jobs_csv=jobs_csv,
            tech_file=tech_file,
            profiles_file=profiles_file,
            tech_limit=tech_limit,
        )
    await dispose_db()
    return evaluate(counts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="核对生产库初始化数据（只读）")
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

    try:
        result = asyncio.run(
            run_verification(
                learning_dir=args.learning_dir,
                jobs_csv=args.jobs_csv,
                tech_file=args.tech_file,
                profiles_file=args.profiles_file,
                tech_limit=args.tech_limit,
            )
        )
    except Exception as exc:  # noqa: BLE001 校验脚本自身出错要给出非零退出码
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
