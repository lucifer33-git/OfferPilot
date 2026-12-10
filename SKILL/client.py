"""OfferPilot 技能 API 命令行客户端（只用 Python 标准库，无第三方依赖）。

覆盖三块能力：简历生成、诊断报告、自动化抓取岗位前沿。
后端接口定义见同目录 SKILL.md。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
SKILL_PREFIX = "/api/v1/skill"
TERMINAL_RESUME_STATUS = {"SUCCEEDED", "FAILED", "TIMEOUT", "CANCELED"}


class SkillApiError(RuntimeError):
    """接口返回 code != 0 或 HTTP 非 2xx。"""

    def __init__(self, status: int, code: int, message: str) -> None:
        self.status = status
        self.code = code
        self.message = message
        super().__init__(f"HTTP {status} code={code} {message}")


class SkillClient:
    def __init__(self, base_url: str = DEFAULT_BASE_URL, token: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{SKILL_PREFIX}{path}"
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=body, method=method)
        request.add_header("Content-Type", "application/json")
        if self.token:
            request.add_header("Authorization", f"Bearer {self.token}")
        for key, value in (headers or {}).items():
            request.add_header(key, value)

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                document = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            try:
                document = json.loads(raw)
            except json.JSONDecodeError:
                raise SkillApiError(exc.code, -1, raw[:200]) from exc
            raise SkillApiError(exc.code, document.get("code", -1), document.get("message", "")) from exc

        if document.get("code") != 0:
            raise SkillApiError(200, document.get("code", -1), document.get("message", ""))
        return document["data"]

    # ---------------------------------------------------------------- 能力
    def capabilities(self) -> dict[str, Any]:
        """GET /api/v1/skill — 能力清单，无需登录。"""
        return self._request("GET", "")

    # ------------------------------------------------------------ 简历生成
    def create_resume(
        self,
        *,
        idempotency_key: str,
        title: str = "我的简历",
        template_id: str = "classic",
        target_job_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"title": title, "template_id": template_id}
        if target_job_id:
            payload["target_job_id"] = target_job_id
        return self._request(
            "POST", "/resumes", payload=payload, headers={"Idempotency-Key": idempotency_key}
        )

    def get_resume(self, task_id: str) -> dict[str, Any]:
        return self._request("GET", f"/resumes/{task_id}")

    def wait_resume(self, task_id: str, *, timeout: float = 180.0, interval: float = 2.0) -> dict[str, Any]:
        """轮询到终态；超时抛 TimeoutError，任务本身仍在后端继续。"""
        deadline = time.monotonic() + timeout
        while True:
            task = self.get_resume(task_id)["task"]
            if task["status"] in TERMINAL_RESUME_STATUS:
                return task
            if time.monotonic() >= deadline:
                raise TimeoutError(f"简历任务 {task_id} 在 {timeout}s 内未完成，当前状态 {task['status']}")
            time.sleep(interval)

    # ------------------------------------------------------------ 诊断报告
    def create_report(
        self,
        *,
        idempotency_key: str,
        target_job_id: str | None = None,
        target_job_title: str | None = None,
        focus: list[str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"focus": focus or []}
        if target_job_id:
            payload["target_job_id"] = target_job_id
        if target_job_title:
            payload["target_job_title"] = target_job_title
        return self._request(
            "POST", "/reports", payload=payload, headers={"Idempotency-Key": idempotency_key}
        )

    def get_report(self, report_id: str) -> dict[str, Any]:
        return self._request("GET", f"/reports/{report_id}")

    # ------------------------------------------------------ 岗位前沿抓取
    def refresh_job_frontier(
        self,
        *,
        include_jobs: bool = True,
        include_tech_frontier: bool = True,
        job_sources: list[str] | None = None,
        details_limit: int | None = None,
        tech_limit: int = 100,
        min_stars: int = 50,
        max_pages: int = 3,
        window_days: int = 30,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "include_jobs": include_jobs,
            "include_tech_frontier": include_tech_frontier,
            "job_sources": job_sources or [],
            "tech_limit": tech_limit,
            "min_stars": min_stars,
            "max_pages": max_pages,
            "window_days": window_days,
        }
        if details_limit is not None:
            payload["details_limit"] = details_limit
        return self._request("POST", "/job-frontier/refresh", payload=payload)

    def get_run(self, run_id: str) -> dict[str, Any]:
        return self._request("GET", f"/job-frontier/refresh/{run_id}")


def _print(document: Any) -> None:
    print(json.dumps(document, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OfferPilot 技能 API 客户端")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="后端地址，默认本地 8000")
    parser.add_argument("--token", default=None, help="登录后的 access_token；抓取能力需要管理员令牌")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("capabilities", help="查看能力清单")

    resume = sub.add_parser("resume", help="生成简历并等待结果")
    resume.add_argument("--key", required=True, help="幂等键（8–64 字符）")
    resume.add_argument("--title", default="我的简历")
    resume.add_argument("--template", default="classic", help="classic / compact / academic / cjk")
    resume.add_argument("--job-id", default=None)
    resume.add_argument("--timeout", type=float, default=180.0)

    report = sub.add_parser("report", help="生成诊断报告")
    report.add_argument("--key", required=True, help="幂等键（8–64 字符）")
    report.add_argument("--job-id", default=None)
    report.add_argument("--job-title", default=None)
    report.add_argument("--focus", default="", help="逗号分隔：SKILL_GAP,SALARY,INTERVIEW,LEARNING,CITY")

    frontier = sub.add_parser("refresh", help="触发岗位 / 技术前沿抓取（管理员）")
    frontier.add_argument("--sources", default="", help="逗号分隔的岗位来源；留空表示全部")
    frontier.add_argument("--no-jobs", action="store_true", help="不抓岗位，只抓技术前沿")
    frontier.add_argument("--no-tech", action="store_true", help="不抓技术前沿，只抓岗位")
    frontier.add_argument("--tech-limit", type=int, default=100)
    frontier.add_argument("--min-stars", type=int, default=50)
    frontier.add_argument("--max-pages", type=int, default=3)
    frontier.add_argument("--window-days", type=int, default=30)
    frontier.add_argument("--wait", type=float, default=0.0, help="大于 0 时轮询到结束")

    args = parser.parse_args(argv)
    client = SkillClient(args.base_url, args.token)

    try:
        if args.command == "capabilities":
            _print(client.capabilities())
        elif args.command == "resume":
            created = client.create_resume(
                idempotency_key=args.key,
                title=args.title,
                template_id=args.template,
                target_job_id=args.job_id,
            )
            _print(client.wait_resume(created["task_id"], timeout=args.timeout))
        elif args.command == "report":
            focus = [item for item in args.focus.split(",") if item]
            _print(
                client.create_report(
                    idempotency_key=args.key,
                    target_job_id=args.job_id,
                    target_job_title=args.job_title,
                    focus=focus,
                )
            )
        else:
            run = client.refresh_job_frontier(
                include_jobs=not args.no_jobs,
                include_tech_frontier=not args.no_tech,
                job_sources=[item for item in args.sources.split(",") if item],
                tech_limit=args.tech_limit,
                min_stars=args.min_stars,
                max_pages=args.max_pages,
                window_days=args.window_days,
            )
            if args.wait > 0:
                deadline = time.monotonic() + args.wait
                while run["status"] in {"queued", "running"} and time.monotonic() < deadline:
                    time.sleep(2)
                    run = client.get_run(run["run_id"])["run"]
            _print(run)
    except SkillApiError as exc:
        print(json.dumps({"error": str(exc), "code": exc.code, "status": exc.status}, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
