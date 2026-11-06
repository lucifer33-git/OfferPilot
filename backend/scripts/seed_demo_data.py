#!/usr/bin/env python3
"""OfferPilot 后端演示种子数据（SQLite / 标准库 sqlite3，可重复执行）。

约束与设计说明：
- 只写入当前 schema 已存在的表；不建表、不改表、不引入 ORM（SQLAlchemy 一律不使用）。
- 幂等：用户按手机号 upsert；种子会话与验证码先按种子范围删除再写入，
  重复执行不会产生重复行。
- 演示账号 13800000000 / Demo@123456 为 UNLIMITED（不限额度）；其他种子账号
  只写简单计数额度，本期不实现积分流水 / 充值 / 套餐。
- 额度扣减属于业务接口职责，种子脚本只负责初始值。

用法（在本机 backend/.venv 下执行）：
    python scripts/seed_demo_data.py            # 写入/刷新种子数据
    python scripts/seed_demo_data.py --reset    # 只清空种子数据（保留其他数据）
    python scripts/seed_demo_data.py --db app.db

前置条件：数据库文件已由 Alembic 或应用建表（首次可执行）：
    alembic upgrade head
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, VerificationError

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_URL = "sqlite+aiosqlite:///./app.db"

DEMO_PHONE = "13800000000"
DEMO_PASSWORD = "Demo@123456"
TEST_PASSWORD = "Test@123456"
# 预留用于"注册流程联调"的手机号：种子只写验证码，不建用户
RESERVED_REGISTER_PHONE = "13900000009"
RESERVED_REGISTER_CODE = "123456"

# 与 app/core/security.py 的 PasswordHasher 参数保持一致
_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# 固定命名空间，保证重复执行时种子记录 ID 稳定
_NS = uuid.UUID("6f1d3c1e-8a5b-4f0e-9d2c-7b3a5e1f0c9d")

# 手机号段为演示保留；真实联调请勿复用
SEED_USERS = [
    {
        "phone": DEMO_PHONE,
        "nickname": "演示用户·阿澈",
        "status": "ACTIVE",
        "password": DEMO_PASSWORD,
        "avatar_url": None,
        "created_days_ago": 30,
        "entitlement_type": "UNLIMITED",
        "quota_remaining": None,
    },
    {
        "phone": "13900000001",
        "nickname": "林小满",
        "status": "ACTIVE",
        "password": TEST_PASSWORD,
        "avatar_url": None,
        "created_days_ago": 21,
        "entitlement_type": "SUFE_FREE",
        "quota_remaining": 20,
    },
    {
        "phone": "13900000002",
        "nickname": "周予安",
        "status": "ACTIVE",
        "password": TEST_PASSWORD,
        "avatar_url": None,
        "created_days_ago": 14,
        "entitlement_type": "STANDARD",
        "quota_remaining": 8,
    },
    {
        "phone": "13900000003",
        "nickname": "陈星野",
        "status": "DISABLED",
        "password": TEST_PASSWORD,
        "avatar_url": None,
        "created_days_ago": 9,
        "entitlement_type": "STANDARD",
        "quota_remaining": 5,
    },
    {
        "phone": "13900000004",
        "nickname": "苏念",
        "status": "DEACTIVATED",
        "password": TEST_PASSWORD,
        "avatar_url": None,
        "created_days_ago": 5,
        "entitlement_type": "STANDARD",
        "quota_remaining": 5,
    },
]

SEED_PHONES = [item["phone"] for item in SEED_USERS]
CODE_PHONES = [*SEED_PHONES, RESERVED_REGISTER_PHONE]

# ---------------------------------------------------------------- 画像 / 岗位种子
SEED_INDUSTRIES = [
    ("IT", "互联网与软件", 10),
    ("FIN", "金融", 20),
    ("EDU", "教育培训", 30),
    ("MANU", "智能制造", 40),
]
SEED_SKILLS = [
    ("SK_PYTHON", "Python", "语言"),
    ("SK_FASTAPI", "FastAPI", "框架"),
    ("SK_MYSQL", "MySQL", "数据库"),
    ("SK_REDIS", "Redis", "中间件"),
    ("SK_DOCKER", "Docker", "工程化"),
    ("SK_GIT", "Git", "工程化"),
    ("SK_SQL", "SQL", "数据库"),
    ("SK_LATEX", "LaTeX", "工具"),
]
SEED_MAJORS = [
    ("M_CS", "计算机科学与技术", "计算机类"),
    ("M_SE", "软件工程", "计算机类"),
    ("M_FIN", "金融学", "经济学类"),
    ("M_STAT", "应用统计学", "统计学类"),
]
SEED_COMPANIES = [
    ("yunqi", "云启科技", "IT", "500-999人", "杭州", True, "企业级 SaaS 与数据中台服务商"),
    ("hezhong", "合众金科", "FIN", "1000-4999人", "上海", True, "面向持牌机构的金融科技服务商"),
    ("xinglian", "星链数据", "IT", "100-499人", "深圳", False, "跨境电商数据服务"),
    ("mingde", "明德教育", "EDU", "100-499人", "杭州", False, "职业教育内容与课程服务"),
]
SEED_JOBS = [
    {
        "slug": "backend-hz",
        "company": "yunqi",
        "title": "后端开发工程师",
        "city": "杭州",
        "industry": "IT",
        "salary": (12000, 20000),
        "education": "BACHELOR",
        "headcount": 5,
        "hired": 2,
        "applicants": 120,
        "days_ago": 2,
        "status": "PUBLISHED",
        "description": "负责企业级数据平台后端服务开发，参与接口设计、性能优化与线上排障。",
        "requirements": (
            "熟悉 Python / FastAPI，掌握 MySQL 索引与事务，了解 Redis 缓存与容器化部署。"
        ),
        "skills": [
            ("SK_PYTHON", "ADVANCED"),
            ("SK_FASTAPI", "INTERMEDIATE"),
            ("SK_MYSQL", "INTERMEDIATE"),
            ("SK_REDIS", "BEGINNER"),
        ],
        "majors": ["M_CS", "M_SE"],
    },
    {
        "slug": "python-sz",
        "company": "xinglian",
        "title": "Python 开发工程师",
        "city": "深圳",
        "industry": "IT",
        "salary": (15000, 25000),
        "education": "BACHELOR",
        "headcount": 3,
        "hired": 1,
        "applicants": 90,
        "days_ago": 4,
        "status": "PUBLISHED",
        "description": "负责跨境商品数据采集、清洗与任务调度服务。",
        "requirements": "熟练 Python 异步编程，了解 Docker 与 CI/CD，有数据管道经验优先。",
        "skills": [
            ("SK_PYTHON", "ADVANCED"),
            ("SK_MYSQL", "INTERMEDIATE"),
            ("SK_DOCKER", "INTERMEDIATE"),
        ],
        "majors": ["M_CS", "M_SE", "M_STAT"],
    },
    {
        "slug": "data-sh",
        "company": "hezhong",
        "title": "数据分析师",
        "city": "上海",
        "industry": "FIN",
        "salary": (10000, 18000),
        "education": "BACHELOR",
        "headcount": 4,
        "hired": 2,
        "applicants": 60,
        "days_ago": 6,
        "status": "PUBLISHED",
        "description": "面向信贷业务做指标体系搭建、专题分析与经营看板。",
        "requirements": "熟练 SQL 与 Python 数据处理，具备业务抽象与报告表达能力。",
        "skills": [("SK_SQL", "ADVANCED"), ("SK_PYTHON", "INTERMEDIATE")],
        "majors": ["M_STAT", "M_FIN", "M_CS"],
    },
    {
        "slug": "fintech-pm-sh",
        "company": "hezhong",
        "title": "金融科技产品助理",
        "city": "上海",
        "industry": "FIN",
        "salary": (9000, 14000),
        "education": "UNLIMITED",
        "headcount": 2,
        "hired": 0,
        "applicants": 30,
        "days_ago": 8,
        "status": "PUBLISHED",
        "description": "协助产品经理完成需求调研、原型走查与上线验收。",
        "requirements": "金融或计算机相关专业，逻辑清晰，能读懂接口文档。",
        "skills": [("SK_PYTHON", "BEGINNER")],
        "majors": ["M_FIN", "M_CS"],
    },
    {
        "slug": "edu-ops-hz",
        "company": "mingde",
        "title": "教育内容运营",
        "city": "杭州",
        "industry": "EDU",
        "salary": (7000, 12000),
        "education": "UNLIMITED",
        "headcount": 3,
        "hired": 1,
        "applicants": 20,
        "days_ago": 10,
        "status": "PUBLISHED",
        "description": "负责职业教育课程内容策划、编辑与学习社群运营。",
        "requirements": "文字功底扎实，有课程设计或社群运营经验优先。",
        "skills": [("SK_LATEX", "BEGINNER")],
        "majors": ["M_FIN", "M_STAT"],
    },
    {
        "slug": "frontend-hz",
        "company": "yunqi",
        "title": "前端开发工程师",
        "city": "杭州",
        "industry": "IT",
        "salary": (11000, 18000),
        "education": "BACHELOR",
        "headcount": 2,
        "hired": 2,
        "applicants": 80,
        "days_ago": 12,
        "status": "PUBLISHED",
        "description": "负责数据平台前端页面与组件库建设。",
        "requirements": "熟悉 TypeScript 与主流框架，关注可访问性与性能。",
        "skills": [("SK_GIT", "INTERMEDIATE")],
        "majors": ["M_CS", "M_SE"],
    },
    {
        "slug": "java-offline",
        "company": "yunqi",
        "title": "Java 开发工程师（已下线）",
        "city": "杭州",
        "industry": "IT",
        "salary": (13000, 21000),
        "education": "BACHELOR",
        "headcount": 2,
        "hired": 2,
        "applicants": 50,
        "days_ago": 20,
        "status": "OFFLINE",
        "description": "用于验证用户端只返回 PUBLISHED 岗位。",
        "requirements": "Spring Boot 与微服务经验。",
        "skills": [("SK_MYSQL", "INTERMEDIATE")],
        "majors": ["M_CS"],
    },
]
SEED_PROFILES = [
    {
        "phone": DEMO_PHONE,
        "real_name": "陈澈",
        "gender": "MALE",
        "school": "上海财经大学",
        "school_code": "SUFE",
        "major": "计算机科学与技术",
        "degree": "BACHELOR",
        "graduation_year": 2027,
        "city": "上海",
        "target_industries": ["IT", "FIN"],
        "target_job_titles": ["后端开发工程师", "数据分析师"],
    },
    {
        "phone": "13900000001",
        "real_name": "林小满",
        "gender": "FEMALE",
        "school": "上海财经大学",
        "school_code": "SUFE",
        "major": "金融学",
        "degree": "BACHELOR",
        "graduation_year": 2027,
        "city": "上海",
        "target_industries": ["FIN"],
        "target_job_titles": ["数据分析师"],
    },
]
SEED_EDUCATIONS = [
    (
        "demo-1",
        DEMO_PHONE,
        "上海财经大学",
        "计算机科学与技术",
        "BACHELOR",
        -3,
        None,
        True,
        3.6,
        "主修数据库、操作系统与软件工程",
    ),
    (
        "lin-1",
        "13900000001",
        "上海财经大学",
        "金融学",
        "BACHELOR",
        -3,
        None,
        True,
        3.8,
        "在读，辅修数据科学",
    ),
]
SEED_PROJECTS = [
    (
        "demo-1",
        DEMO_PHONE,
        "校园二手交易平台",
        "后端开发",
        -1,
        -0.5,
        "FastAPI + MySQL 实现商品、订单与站内信，压测 2000 并发。",
        ["Python", "FastAPI", "MySQL"],
        ["接口 P95 延迟 80ms", "支撑 2000 并发压测"],
    ),
    (
        "demo-2",
        DEMO_PHONE,
        "课程知识库检索",
        "算法与数据",
        -2,
        -1.5,
        "基于向量检索的课程资料问答，覆盖 3 万条文档。",
        ["Python", "Redis", "Docker"],
        ["召回率提升 18%", "容器化一键部署"],
    ),
    (
        "lin-1",
        "13900000001",
        "消费信贷资产分析",
        "数据分析",
        -1,
        None,
        "对 10 万条脱敏样本做逾期分层与特征分析。",
        ["SQL", "Python"],
        ["产出 6 页经营分析报告"],
    ),
]
SEED_USER_SKILLS = [
    (DEMO_PHONE, "SK_PYTHON", "Python", "ADVANCED"),
    (DEMO_PHONE, "SK_FASTAPI", "FastAPI", "INTERMEDIATE"),
    (DEMO_PHONE, "SK_MYSQL", "MySQL", "INTERMEDIATE"),
    (DEMO_PHONE, "SK_GIT", "Git", "INTERMEDIATE"),
    (DEMO_PHONE, "SK_REDIS", "Redis", "BEGINNER"),
    ("13900000001", "SK_SQL", "SQL", "ADVANCED"),
    ("13900000001", "SK_PYTHON", "Python", "INTERMEDIATE"),
]


def utc_naive_now() -> datetime:
    """与应用一致：库内时间统一存 UTC 朴素时间。"""
    return datetime.now(UTC).replace(tzinfo=None)


def fmt(moment: datetime) -> str:
    """SQLAlchemy 在 SQLite 中的 DATETIME 文本格式。"""
    return moment.strftime("%Y-%m-%d %H:%M:%S.%f")


def seed_id(kind: str, key: str) -> str:
    return str(uuid.uuid5(_NS, f"{kind}:{key}"))


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def jti_for(key: str) -> str:
    return hashlib.sha256(f"seed-jti:{key}".encode()).hexdigest()[:32]


def read_dotenv() -> dict[str, str]:
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values


def resolve_db_path(cli_path: str | None) -> Path:
    """显式参数 > 环境变量 > .env > 默认值；非 SQLite 直接给出阻塞说明。"""
    if cli_path:
        candidate = cli_path
    else:
        url = os.getenv("DATABASE_URL") or read_dotenv().get("DATABASE_URL") or DEFAULT_URL
        if not url.startswith("sqlite"):
            raise SystemExit(
                f"当前 DATABASE_URL 不是 SQLite：{url}\n"
                "本脚本不会连接 MySQL，请提供 host/port/库名/用户名/密码后改用对应方案。"
            )
        candidate = url.rsplit("///", 1)[-1]
    path = Path(candidate)
    return path if path.is_absolute() else (BASE_DIR / path).resolve()


def check_tables(conn: sqlite3.Connection) -> None:
    required = {
        "users",
        "user_sessions",
        "verification_codes",
        "student_profiles",
        "educations",
        "project_experiences",
        "user_skills",
        "dim_industry",
        "dim_skill",
        "dim_major",
        "companies",
        "jobs",
        "job_skills",
        "job_majors",
    }
    existing = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing = required - existing
    if missing:
        raise SystemExit(
            f"缺少表：{', '.join(sorted(missing))}。请先执行：\n"
            "  alembic upgrade head\n"
            '或（仅本地开发）：python -c "import asyncio; from app.db.session import init_db; '
            'asyncio.run(init_db())"'
        )


def seed_users(conn: sqlite3.Connection, now: datetime) -> dict[str, str]:
    """按手机号 upsert，返回 {phone: user_id}。"""
    ids: dict[str, str] = {}
    for item in SEED_USERS:
        phone = item["phone"]
        password_hash = _hasher.hash(item["password"])
        created_at = now - timedelta(days=item["created_days_ago"])
        existing = conn.execute("SELECT id FROM users WHERE phone = ?", (phone,)).fetchone()
        user_id = existing[0] if existing else seed_id("user", phone)
        ids[phone] = user_id
        if existing:
            conn.execute(
                """
                UPDATE users
                   SET password_hash = ?, nickname = ?, avatar_url = ?, status = ?,
                       entitlement_type = ?, quota_remaining = ?, updated_at = ?
                 WHERE id = ?
                """,
                (
                    password_hash,
                    item["nickname"],
                    item["avatar_url"],
                    item["status"],
                    item["entitlement_type"],
                    item["quota_remaining"],
                    fmt(now),
                    user_id,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO users
                    (id, phone, password_hash, nickname, avatar_url, status,
                     entitlement_type, quota_remaining, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    phone,
                    password_hash,
                    item["nickname"],
                    item["avatar_url"],
                    item["status"],
                    item["entitlement_type"],
                    item["quota_remaining"],
                    fmt(created_at),
                    fmt(now),
                ),
            )
    return ids


def seed_catalog(conn: sqlite3.Connection, now: datetime) -> tuple[int, int]:
    """字典 / 企业 / 岗位：按固定 ID 重建，保证重复执行不叠加。"""
    for code, name, sort_order in SEED_INDUSTRIES:
        conn.execute(
            "INSERT OR REPLACE INTO dim_industry "
            "(code, name, parent_code, sort_order, created_at, updated_at) "
            "VALUES (?, ?, NULL, ?, ?, ?)",
            (code, name, sort_order, fmt(now), fmt(now)),
        )
    for code, name, category in SEED_SKILLS:
        conn.execute(
            "INSERT OR REPLACE INTO dim_skill "
            "(code, name, category, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (code, name, category, fmt(now), fmt(now)),
        )
    for code, name, category in SEED_MAJORS:
        conn.execute(
            "INSERT OR REPLACE INTO dim_major "
            "(code, name, category, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (code, name, category, fmt(now), fmt(now)),
        )
    for slug, name, industry, scale, city, is_target, description in SEED_COMPANIES:
        conn.execute(
            """
            INSERT OR REPLACE INTO companies
                (id, name, industry_code, scale, city, is_target, description,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                seed_id("company", slug),
                name,
                industry,
                scale,
                city,
                int(is_target),
                description,
                fmt(now),
                fmt(now),
            ),
        )

    job_ids = [seed_id("job", item["slug"]) for item in SEED_JOBS]
    conn.execute(
        "DELETE FROM job_skills WHERE job_id IN ({})".format(",".join("?" * len(job_ids))), job_ids
    )
    conn.execute(
        "DELETE FROM job_majors WHERE job_id IN ({})".format(",".join("?" * len(job_ids))), job_ids
    )
    conn.execute("DELETE FROM jobs WHERE id IN ({})".format(",".join("?" * len(job_ids))), job_ids)

    for item in SEED_JOBS:
        conn.execute(
            """
            INSERT INTO jobs
                (id, company_id, company_name, title, industry_code, city,
                 salary_min, salary_max, education_required, headcount, hired_count,
                 applicants_30d, description, requirements, source, status, dedup_hash,
                 published_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                seed_id("job", item["slug"]),
                seed_id("company", item["company"]),
                next(row[1] for row in SEED_COMPANIES if row[0] == item["company"]),
                item["title"],
                item["industry"],
                item["city"],
                item["salary"][0],
                item["salary"][1],
                item["education"],
                item["headcount"],
                item["hired"],
                item["applicants"],
                item["description"],
                item["requirements"],
                "seed",
                item["status"],
                sha256_hex(f"seed:{item['slug']}"),
                fmt(now - timedelta(days=item["days_ago"])),
                fmt(now),
                fmt(now),
            ),
        )
        for skill_code, level in item["skills"]:
            conn.execute(
                "INSERT INTO job_skills (job_id, skill_code, required_level) VALUES (?, ?, ?)",
                (seed_id("job", item["slug"]), skill_code, level),
            )
        for major_code in item["majors"]:
            conn.execute(
                "INSERT INTO job_majors (job_id, major_code, weight) VALUES (?, ?, ?)",
                (seed_id("job", item["slug"]), major_code, 100),
            )
    return len(job_ids), len(SEED_COMPANIES)


def seed_profiles(conn: sqlite3.Connection, user_ids: dict[str, str], now: datetime) -> None:
    """画像 / 教育 / 项目 / 技能：按种子用户整体重建，避免残留。"""
    phones = [profile["phone"] for profile in SEED_PROFILES]
    profile_users = [user_ids[phone] for phone in phones]
    placeholders = ",".join("?" * len(profile_users))
    for table in ("educations", "project_experiences", "user_skills", "student_profiles"):
        conn.execute(f"DELETE FROM {table} WHERE user_id IN ({placeholders})", profile_users)

    for profile in SEED_PROFILES:
        user_id = user_ids[profile["phone"]]
        conn.execute(
            """
            INSERT INTO student_profiles
                (id, user_id, real_name, gender, school, school_code, major, degree,
                 graduation_year, city, target_industries, target_job_titles,
                 profile_completeness, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                seed_id("profile", profile["phone"]),
                user_id,
                profile["real_name"],
                profile["gender"],
                profile["school"],
                profile["school_code"],
                profile["major"],
                profile["degree"],
                profile["graduation_year"],
                profile["city"],
                json.dumps(profile["target_industries"], ensure_ascii=False),
                json.dumps(profile["target_job_titles"], ensure_ascii=False),
                90,
                fmt(now),
                fmt(now),
            ),
        )

    for (
        key,
        phone,
        school,
        major,
        degree,
        start_years,
        end_years,
        is_current,
        gpa,
        description,
    ) in SEED_EDUCATIONS:
        start_date = (now + timedelta(days=365 * start_years)).date()
        end_date = (now + timedelta(days=365 * end_years)).date() if end_years is not None else None
        conn.execute(
            """
            INSERT INTO educations
                (id, user_id, school, major, degree, start_date, end_date, is_current,
                 gpa, description, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                seed_id("education", key),
                user_ids[phone],
                school,
                major,
                degree,
                start_date.isoformat(),
                end_date.isoformat() if end_date else None,
                int(is_current),
                gpa,
                description,
                fmt(now),
                fmt(now),
            ),
        )

    for (
        key,
        phone,
        name,
        role,
        start_years,
        end_years,
        description,
        tech_stack,
        highlights,
    ) in SEED_PROJECTS:
        start_date = (now + timedelta(days=365 * start_years)).date()
        end_date = (now + timedelta(days=365 * end_years)).date() if end_years is not None else None
        conn.execute(
            """
            INSERT INTO project_experiences
                (id, user_id, name, role, start_date, end_date, description, tech_stack, highlights,
                 link, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                seed_id("project", key),
                user_ids[phone],
                name,
                role,
                start_date.isoformat(),
                end_date.isoformat() if end_date else None,
                description,
                json.dumps(tech_stack, ensure_ascii=False),
                json.dumps(highlights, ensure_ascii=False),
                fmt(now),
                fmt(now),
            ),
        )

    for phone, skill_code, skill_name, level in SEED_USER_SKILLS:
        conn.execute(
            """
            INSERT INTO user_skills
                (id, user_id, skill_code, skill_name, level, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                seed_id("user_skill", f"{phone}:{skill_code}"),
                user_ids[phone],
                skill_code,
                skill_name,
                level,
                fmt(now),
                fmt(now),
            ),
        )


def delete_seed_catalog(conn: sqlite3.Connection) -> tuple[int, int]:
    job_ids = [seed_id("job", item["slug"]) for item in SEED_JOBS]
    conn.execute(
        "DELETE FROM job_skills WHERE job_id IN ({})".format(",".join("?" * len(job_ids))), job_ids
    )
    conn.execute(
        "DELETE FROM job_majors WHERE job_id IN ({})".format(",".join("?" * len(job_ids))), job_ids
    )
    jobs = conn.execute(
        "DELETE FROM jobs WHERE id IN ({})".format(",".join("?" * len(job_ids))), job_ids
    ).rowcount
    companies = conn.execute(
        "DELETE FROM companies WHERE id IN ({})".format(",".join("?" * len(SEED_COMPANIES))),
        [seed_id("company", row[0]) for row in SEED_COMPANIES],
    ).rowcount
    for code, _name, _order in SEED_INDUSTRIES:
        conn.execute("DELETE FROM dim_industry WHERE code = ?", (code,))
    for code, _name, _category in SEED_SKILLS:
        conn.execute("DELETE FROM dim_skill WHERE code = ?", (code,))
    for code, _name, _category in SEED_MAJORS:
        conn.execute("DELETE FROM dim_major WHERE code = ?", (code,))
    return jobs, companies


def build_session_rows(user_ids: dict[str, str], now: datetime) -> list[tuple]:
    """构造覆盖「正常 / 已轮换 / 已撤销 / 已过期」的会话记录。"""
    successor_jti = jti_for("demo_successor")
    rows = [
        # 演示账号当前有效会话（可代表"已登录设备"）
        (
            "demo_active",
            DEMO_PHONE,
            now - timedelta(hours=2),
            now + timedelta(days=6, hours=22),
            None,
            None,
            None,
        ),
        # 演示账号历史会话：已被轮换，replaced_by 指向后继
        (
            "demo_rotated",
            DEMO_PHONE,
            now - timedelta(days=3),
            now + timedelta(days=4),
            now - timedelta(days=3) + timedelta(hours=1),
            successor_jti,
            None,
        ),
        # 演示账号轮换后的后继会话
        (
            "demo_successor",
            DEMO_PHONE,
            now - timedelta(days=3) + timedelta(hours=1),
            now + timedelta(days=4, hours=1),
            None,
            None,
            None,
        ),
        # 普通账号：主动登出撤销
        (
            "test_revoked",
            "13900000001",
            now - timedelta(days=5),
            now + timedelta(days=2),
            None,
            None,
            now - timedelta(days=4),
        ),
        # 普通账号：已过期未撤销（用于过期校验分支）
        (
            "test_expired",
            "13900000002",
            now - timedelta(days=9),
            now - timedelta(days=2),
            None,
            None,
            None,
        ),
    ]
    result = []
    for key, phone, issued_at, expires_at, rotated_at, replaced_by, revoked_at in rows:
        result.append(
            (
                seed_id("session", key),
                user_ids[phone],
                jti_for(key),
                jti_for(f"{key}:access"),
                fmt(issued_at),
                fmt(expires_at),
                fmt(rotated_at) if rotated_at else None,
                replaced_by,
                fmt(revoked_at) if revoked_at else None,
                "OfferPilot Demo Client",
            )
        )
    return result


def build_code_rows(now: datetime) -> list[tuple]:
    """覆盖：已消费 / 尝试次数耗尽 / 已过期 / 可直接用于注册联调。"""
    rows = [
        # 已消费（注册成功后作废）
        (
            "code_consumed",
            DEMO_PHONE,
            "246810",
            now - timedelta(days=2),
            now - timedelta(days=2) - timedelta(minutes=5),
            now - timedelta(days=2) - timedelta(minutes=4, seconds=30),
            0,
        ),
        # 尝试次数耗尽（第 5 次失败后作废，未消费）
        (
            "code_attempts",
            "13900000002",
            "135790",
            now - timedelta(minutes=30),
            now + timedelta(minutes=4, seconds=30),
            None,
            5,
        ),
        # 已过期未消费
        (
            "code_expired",
            "13900000003",
            "112233",
            now - timedelta(hours=2),
            now - timedelta(hours=1, minutes=55),
            None,
            1,
        ),
        # 预留手机号：明文 123456，5 分钟内有效，可直接跑注册流程
        (
            "code_fresh",
            RESERVED_REGISTER_PHONE,
            RESERVED_REGISTER_CODE,
            now,
            now + timedelta(minutes=5),
            None,
            0,
        ),
    ]
    return [
        (
            seed_id("code", key),
            phone,
            "REGISTER",
            sha256_hex(code),
            attempts,
            fmt(expires_at),
            fmt(consumed_at) if consumed_at else None,
            fmt(created_at),
        )
        for key, phone, code, created_at, expires_at, consumed_at, attempts in rows
    ]


def delete_seed_rows(conn: sqlite3.Connection) -> tuple[int, int, int, int, int]:
    """按种子范围清理；只删种子手机号/预留手机号相关数据，不动其他用户。"""
    user_ids = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM users WHERE phone IN ({})".format(",".join("?" * len(SEED_PHONES))),
            SEED_PHONES,
        )
    ]
    sessions = 0
    if user_ids:
        placeholders = ",".join("?" * len(user_ids))
        conn.execute(f"DELETE FROM reports WHERE user_id IN ({placeholders})", user_ids)
        conn.execute(f"DELETE FROM data_snapshots WHERE user_id IN ({placeholders})", user_ids)
        for table in ("educations", "project_experiences", "user_skills", "student_profiles"):
            conn.execute(f"DELETE FROM {table} WHERE user_id IN ({placeholders})", user_ids)
        cursor = conn.execute(
            f"DELETE FROM user_sessions WHERE user_id IN ({placeholders})", user_ids
        )
        sessions = cursor.rowcount
    codes = conn.execute(
        "DELETE FROM verification_codes WHERE phone IN ({})".format(
            ",".join("?" * len(CODE_PHONES))
        ),
        CODE_PHONES,
    ).rowcount
    users = conn.execute(
        "DELETE FROM users WHERE phone IN ({})".format(",".join("?" * len(SEED_PHONES))),
        SEED_PHONES,
    ).rowcount
    jobs, companies = delete_seed_catalog(conn)
    return users, sessions, codes, jobs, companies


def print_summary(conn: sqlite3.Connection, conn_name: str) -> None:
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    seed_users = conn.execute(
        "SELECT COUNT(*) FROM users WHERE phone IN ({})".format(",".join("?" * len(SEED_PHONES))),
        SEED_PHONES,
    ).fetchone()[0]
    sessions = conn.execute(
        "SELECT COUNT(*) FROM user_sessions WHERE user_id IN "
        "(SELECT id FROM users WHERE phone IN ({}))".format(",".join("?" * len(SEED_PHONES))),
        SEED_PHONES,
    ).fetchone()[0]
    codes = conn.execute(
        "SELECT COUNT(*) FROM verification_codes WHERE phone IN ({})".format(
            ",".join("?" * len(CODE_PHONES))
        ),
        CODE_PHONES,
    ).fetchone()[0]
    demo_row = conn.execute(
        "SELECT password_hash, status, entitlement_type, quota_remaining "
        "FROM users WHERE phone = ?",
        (DEMO_PHONE,),
    ).fetchone()
    try:
        password_ok = bool(demo_row) and _hasher.verify(demo_row[0], DEMO_PASSWORD)
    except (VerificationError, Argon2Error):
        password_ok = False
    jobs = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    profiles = conn.execute("SELECT COUNT(*) FROM student_profiles").fetchone()[0]
    print(f"数据库文件        : {conn_name}")
    print(f"用户总数 / 种子    : {total_users} / {seed_users}（含 {DEMO_PHONE} 演示账号）")
    print(f"种子会话记录       : {sessions} 条（有效 / 已轮换 / 已撤销 / 已过期）")
    print(f"种子验证码记录     : {codes} 条（已消费 / 次数耗尽 / 过期 / 可用）")
    print(f"企业 / 岗位        : {companies} / {jobs}（含 1 条 OFFLINE 用于验证过滤）")
    print(f"学生画像           : {profiles} 条（含教育 / 项目 / 技能）")
    print(f"演示账号状态       : {demo_row[1] if demo_row else '不存在'}")
    print(
        "演示账号额度       : "
        + (
            f"{demo_row[2]} / {demo_row[3] if demo_row[3] is not None else '不限'}"
            if demo_row
            else "不存在"
        )
    )
    print(f"演示账号密码校验   : {'通过' if password_ok else '失败'}")
    print(f"演示账号密码       : {DEMO_PASSWORD}")
    print(
        f"联调可用验证码     : {RESERVED_REGISTER_PHONE} -> {RESERVED_REGISTER_CODE}"
        "（5 分钟内有效）"
    )


ALLOWED_SEED_ENVS = {"local", "test"}


def assert_seed_environment() -> None:
    """生产硬校验：非 local/test 一律拒绝写入演示账号。"""
    env = (os.getenv("APP_ENV") or read_dotenv().get("APP_ENV") or "").strip().lower()
    if env not in ALLOWED_SEED_ENVS:
        raise SystemExit(
            f"拒绝写入演示账号：APP_ENV={env or '未设置'}（仅允许 local / test）。\n"
            "生产与预发环境禁止运行本脚本。"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="写入 OfferPilot 演示种子数据（SQLite）")
    parser.add_argument("--db", help="SQLite 文件路径，默认读取 DATABASE_URL / .env")
    parser.add_argument("--reset", action="store_true", help="只清空种子数据，不写入")
    args = parser.parse_args()

    assert_seed_environment()

    db_path = resolve_db_path(args.db)
    if not db_path.exists():
        raise SystemExit(
            f"数据库文件不存在：{db_path}\n请先执行应用建表：\n"
            '  python -c "import asyncio; from app.db.session import init_db; '
            'asyncio.run(init_db())"'
        )

    conn = sqlite3.connect(db_path)
    try:
        check_tables(conn)

        if args.reset:
            users, sessions, codes, jobs, companies = delete_seed_rows(conn)
            conn.commit()
            print(
                f"已清空种子数据：users={users}, sessions={sessions}, codes={codes}, "
                f"jobs={jobs}, companies={companies}"
            )
            print("其他手机号的数据未受影响；如需整库重建，请自行备份后删除 app.db 并重新建表。")
            return 0

        now = utc_naive_now()
        user_ids = seed_users(conn, now)
        seed_catalog(conn, now)
        seed_profiles(conn, user_ids, now)
        # 先按种子用户清理旧会话，保证重复执行不叠加
        conn.execute(
            "DELETE FROM user_sessions WHERE user_id IN ({})".format(",".join("?" * len(user_ids))),
            list(user_ids.values()),
        )
        conn.executemany(
            """
            INSERT INTO user_sessions
                (id, user_id, jti, access_jti, issued_at, expires_at,
                 rotated_at, replaced_by, revoked_at, user_agent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            build_session_rows(user_ids, now),
        )
        conn.execute(
            "DELETE FROM verification_codes WHERE phone IN ({})".format(
                ",".join("?" * len(CODE_PHONES))
            ),
            CODE_PHONES,
        )
        conn.executemany(
            """
            INSERT INTO verification_codes
                (id, phone, scene, code_hash, attempts, expires_at, consumed_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            build_code_rows(now),
        )
        conn.commit()
        print_summary(conn, str(db_path))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
