#!/usr/bin/env python3
"""演示账号简历正文种子：通过真实 HTTP 接口补齐教育 / 项目 / 技能。

背景：
- 简历模板正文只读取 `educations` / `project_experiences` / `user_skills` 三类数据，
  学号注册的新账号这三类为空，生成出的 PDF 只有抬头一行。
- 接口本身已存在（GET/POST/PATCH/DELETE /users/me/educations、
  GET/POST/PATCH/DELETE /users/me/projects、PUT /users/me/skills），
  但前端暂无录入入口，演示前用本脚本补齐。

幂等：教育 / 项目先 GET 全量再逐条 DELETE，然后按下方常量重建；技能为覆盖式 PUT。
重复执行不会叠加，也不会改写脚本以外的账号。

用法（后端已启动）：
    python scripts/seed_demo_resume.py
    python scripts/seed_demo_resume.py --base-url http://127.0.0.1:8000 --student-id 2026123456
    python scripts/seed_demo_resume.py --phone 13800000000 --password Demo@123456
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_STUDENT_ID = "2026123456"
DEFAULT_PASSWORD = "Passw0rd2026"

PROFILE = {
    "real_name": "陆一鸣",
    "gender": "MALE",
    "school": "上海财经大学",
    "school_code": "SUFE",
    "major": "信息管理与信息系统",
    "degree": "BACHELOR",
    "graduation_year": 2027,
    "city": "上海",
    "target_industries": ["FIN", "IT"],
    "target_job_titles": ["数据分析师", "行业研究助理"],
}

EDUCATIONS = [
    {
        "school": "上海财经大学",
        "major": "信息管理与信息系统",
        "degree": "BACHELOR",
        "start_date": "2023-09-01",
        "end_date": None,
        "is_current": True,
        "gpa": 3.7,
        "description": (
            "主修数据结构、数据库系统、计量经济学与商务数据分析；"
            "连续两年获校级奖学金，担任数据分析社团技术负责人。"
        ),
    },
    {
        "school": "上海财经大学",
        "major": "金融学（辅修）",
        "degree": "BACHELOR",
        "start_date": "2024-09-01",
        "end_date": "2026-06-30",
        "is_current": False,
        "gpa": 3.6,
        "description": "辅修公司金融、投资学与财务报表分析，完成 18 学分辅修课程。",
    },
]

PROJECTS = [
    {
        "name": "华泰证券研究所金融组实习",
        "role": "研究助理",
        "start_date": "2025-07-01",
        "end_date": "2025-09-30",
        "description": (
            "覆盖券商与财富管理板块，跟踪 12 家上市券商季报：搭建三表模型并更新盈利预测，"
            "独立完成 2 篇行业专题的数据底稿与图表；实习期末向组内汇报区域经纪业务佣金率变化。"
        ),
        "tech_stack": ["Excel", "Wind", "Python", "财务建模"],
        "highlights": [
            "更新 12 家公司盈利预测模型，关键假设误差控制在 5% 以内",
            "完成 2 篇行业专题的数据底稿与 30+ 张图表",
            "搭建佣金率与托管规模的周度跟踪表，被组内沿用",
        ],
        "link": None,
    },
    {
        "name": "A股财报文本挖掘与因子回测",
        "role": "数据负责人",
        "start_date": "2025-03-01",
        "end_date": "2025-06-30",
        "description": (
            "基于 2019–2024 年 A 股年报与季报文本，构建管理层语调、风险披露密度等 6 个文本因子；"
            "用 MySQL 管理 40 万条公告分句，Python 完成因子中性化与分层回测，并输出研究报告。"
        ),
        "tech_stack": ["Python", "pandas", "SQL", "MySQL"],
        "highlights": [
            "文本因子多空组合样本内年化收益 9.8%",
            "处理 40 万条公告分句，单次检索延迟降至 0.3s",
            "产出 20 页研究报告并通过课程答辩",
        ],
        "link": None,
    },
]

SKILLS = [
    {"name": "Python", "level": "ADVANCED"},
    {"name": "SQL", "level": "ADVANCED"},
    {"name": "Excel", "level": "ADVANCED"},
    {"name": "Wind", "level": "INTERMEDIATE"},
    {"name": "pandas", "level": "INTERMEDIATE"},
    {"name": "MySQL", "level": "INTERMEDIATE"},
    {"name": "财务建模", "level": "INTERMEDIATE"},
    {"name": "LaTeX", "level": "BEGINNER"},
]


class HttpResult:
    def __init__(self, status: int, payload: dict | None, raw: bytes) -> None:
        self.status = status
        self.payload = payload
        self.raw = raw

    @property
    def data(self) -> dict:
        return (self.payload or {}).get("data") or {}

    @property
    def code(self) -> int | None:
        return (self.payload or {}).get("code")


def request(
    base_url: str, method: str, path: str, body: dict | None = None, token: str | None = None
) -> HttpResult:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base_url + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            payload = json.loads(raw) if raw else None
            return HttpResult(resp.status, payload, raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            payload = None
        return HttpResult(exc.code, payload, raw)


def fail(message: str, result: HttpResult | None = None) -> None:
    print(f"失败：{message}")
    if result is not None:
        print(f"  HTTP {result.status} body={result.raw[:400]!r}")
    sys.exit(2)


def login(args: argparse.Namespace) -> str:
    account = {"student_id": args.student_id} if args.student_id else {"phone": args.phone}
    result = request(
        args.base_url, "POST", "/api/v1/auth/login", {**account, "password": args.password}
    )
    if result.status == 200:
        print(f"登录成功：{args.student_id or args.phone}")
        return result.data["tokens"]["access_token"]

    if args.student_id:
        register = request(
            args.base_url,
            "POST",
            "/api/v1/auth/register",
            {
                "method": "student_id",
                "student_id": args.student_id,
                "password": args.password,
                "agree_terms": True,
            },
        )
        if register.status == 201:
            print(f"账号不存在，已注册：{args.student_id}")
            return register.data["tokens"]["access_token"]
        if register.status != 409:
            fail("注册失败", register)

    fail("登录失败（账号不存在或密码不一致）", result)
    raise AssertionError("unreachable")


def clear_list(base_url: str, token: str, resource: str) -> int:
    listed = request(base_url, "GET", f"/api/v1/users/me/{resource}", token=token)
    if listed.status != 200:
        fail(f"读取 {resource} 失败", listed)
    count = 0
    for item in listed.data.get("items", []):
        deleted = request(
            base_url, "DELETE", f"/api/v1/users/me/{resource}/{item['id']}", token=token
        )
        if deleted.status != 204:
            fail(f"删除 {resource}/{item['id']} 失败", deleted)
        count += 1
    return count


def seed(base_url: str, token: str) -> None:
    profile = request(base_url, "PATCH", "/api/v1/users/me", PROFILE, token)
    if profile.status != 200:
        fail("更新画像失败", profile)
    print("画像已更新：上海财经大学 / 信息管理与信息系统 / 2027 届")

    removed = clear_list(base_url, token, "educations")
    for item in EDUCATIONS:
        created = request(base_url, "POST", "/api/v1/users/me/educations", item, token)
        if created.status != 201:
            fail("新增教育经历失败", created)
    print(f"教育经历：清理 {removed} 条，写入 {len(EDUCATIONS)} 条")

    removed = clear_list(base_url, token, "projects")
    for item in PROJECTS:
        created = request(base_url, "POST", "/api/v1/users/me/projects", item, token)
        if created.status != 201:
            fail("新增项目经验失败", created)
    print(f"项目经验：清理 {removed} 条，写入 {len(PROJECTS)} 条")

    skills = request(base_url, "PUT", "/api/v1/users/me/skills", {"skills": SKILLS}, token)
    if skills.status != 200:
        fail("更新技能失败", skills)
    print(f"技能：写入 {len(SKILLS)} 条（覆盖式）")

    me = request(base_url, "GET", "/api/v1/users/me", token=token)
    if me.status != 200:
        fail("读取画像失败", me)
    educations = request(base_url, "GET", "/api/v1/users/me/educations", token=token)
    projects = request(base_url, "GET", "/api/v1/users/me/projects", token=token)
    if educations.status != 200 or projects.status != 200:
        fail("读取教育/项目列表失败", educations if educations.status != 200 else projects)
    user = me.data["user"]
    print(
        "完成：profile_completeness="
        f"{user['profile_completeness']}，education={len(educations.data['items'])}，"
        f"project={len(projects.data['items'])}，skills={len(user['skills'])}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="通过真实接口补齐演示账号简历正文")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="后端地址")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--student-id", default=DEFAULT_STUDENT_ID, help="演示学号")
    group.add_argument("--phone", help="改用手机号演示账号")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="账号密码")
    args = parser.parse_args()

    token = login(args)
    seed(args.base_url, token)
    return 0


if __name__ == "__main__":
    sys.exit(main())
