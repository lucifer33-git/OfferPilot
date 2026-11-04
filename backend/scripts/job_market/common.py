# -*- coding: utf-8 -*-
"""OfferPilot 岗位市场数据管道公共工具。

本模块只做路径、时间、HTTP 与会话的基础封装，不包含任何业务规则。
所有网络请求均为公开页面低频只读访问，不登录、不提交表单、不采集个人信息。
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

# 北京时间固定偏移，避免依赖系统时区设置
CST = timezone(timedelta(hours=8))

# 项目根目录：backend/scripts/job_market/common.py -> OfferPilot
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = PROJECT_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data" / "jobs"
RAW_DIR = DATA_DIR / "raw"
NORMALIZED_DIR = DATA_DIR / "normalized"
AGGREGATE_DIR = DATA_DIR / "aggregates"

USER_AGENT = (
    "OfferPilotDataBot/1.0 (job-market research; low-rate read-only; "
    "contact: project maintainer)"
)

SESSION_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


def now_cst() -> datetime:
    """返回带北京时区的当前时间。"""
    return datetime.now(CST)


def iso_now() -> str:
    """返回 ISO8601 时间字符串，精确到秒。"""
    return now_cst().isoformat(timespec="seconds")


def today_str() -> str:
    """返回北京时间的 YYYY-MM-DD。"""
    return now_cst().date().isoformat()


def ensure_dirs() -> None:
    """创建数据管道需要的目录，重复调用安全。"""
    for directory in (DATA_DIR, RAW_DIR, NORMALIZED_DIR, AGGREGATE_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def write_json(path: Path, payload: object) -> None:
    """以 UTF-8、保留中文的方式原子写入 JSON。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def read_json(path: Path) -> object:
    """读取 JSON 文件。"""
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def make_session() -> requests.Session:
    """创建带统一 UA 的会话，并配置有限重试。"""
    session = requests.Session()
    session.headers.update(SESSION_HEADERS)
    return session


def request_json(
    session: requests.Session,
    method: str,
    url: str,
    *,
    retries: int = 3,
    timeout: int = 30,
    **kwargs,
) -> object:
    """请求 JSON，失败时做短次数退避重试，仍失败则抛出异常。"""
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            response = session.request(method, url, timeout=timeout, **kwargs)
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"请求失败: {method} {url}: {last_exc}")


def check_robots(
    session: requests.Session, base_url: str, path: str, *, log=print
) -> tuple[bool, str]:
    """按 robots.txt 判断路径是否允许抓取。

    说明：企业招聘站常把 robots.txt 重定向到 HTML 404 页面，或直接返回 JSON 404。
    这类响应不构成有效 robots 规则，按“无规则”处理，但会在日志与合规文档中如实记录。
    """
    from urllib.robotparser import RobotFileParser

    robots_url = base_url.rstrip("/") + "/robots.txt"
    try:
        response = session.get(robots_url, timeout=15)
    except Exception as exc:  # noqa: BLE001
        log(f"[robots] 无法获取 {robots_url}: {exc}，按无 robots 规则处理")
        return True, "robots_unreachable"

    body = response.text or ""
    content_type = response.headers.get("content-type", "").lower()
    looks_like_html = body.lstrip().startswith("<") or body.lstrip().startswith("{")
    if response.status_code != 200 or looks_like_html or "html" in content_type:
        log(f"[robots] {robots_url} 无有效 robots 文件（status={response.status_code}）")
        return True, "no_valid_robots"

    parser = RobotFileParser()
    parser.parse(body.splitlines())
    allowed = parser.can_fetch(USER_AGENT, base_url.rstrip("/") + path)
    log(f"[robots] {robots_url} can_fetch({path})={allowed}")
    return allowed, "valid_robots"


def rel_to_data(path: Path) -> str:
    """把绝对路径转换成相对 backend/data/jobs 的路径，便于跨机器追溯。"""
    try:
        return str(path.resolve().relative_to(DATA_DIR.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)
