# -*- coding: utf-8 -*-
"""公开校招岗位采集器。

用法：
    python -m backend.scripts.job_market.collect --source all
    python -m backend.scripts.job_market.collect --source tencent_campus --details-limit 20

产物：backend/data/jobs/raw/<YYYY-MM-DD>/<source_id>.json
特性：同一日期重复执行会覆盖同日快照，不产生重复文件；只读公开页面，不登录、不投递。
"""
from __future__ import annotations

import argparse
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from .common import (
    RAW_DIR,
    check_robots,
    ensure_dirs,
    iso_now,
    make_session,
    read_json,
    request_json,
    today_str,
    write_json,
)
from .sources import SOURCES

# 详情并发数保持较低，避免对公开站点造成压力
DETAIL_WORKERS = 4
DETAIL_SLEEP_SECONDS = 0.08

_thread_local = threading.local()


def _thread_session() -> requests.Session:
    """每个线程独立 Session，避免 requests.Session 跨线程共享。"""
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = make_session()
        _thread_local.session = session
    return session


def _tencent_detail(post_id: str) -> dict:
    """获取单个腾讯岗位详情，失败时返回空详情并记录状态。"""
    session = _thread_session()
    time.sleep(DETAIL_SLEEP_SECONDS)
    try:
        payload = request_json(
            session,
            "GET",
            SOURCES["tencent_campus"]["detail_api"],
            params={"postId": post_id},
            timeout=20,
            retries=2,
        )
        data = payload.get("data") or {}
        sub_directions = [
            item.get("name") for item in (data.get("subDirectionDtos") or []) if item.get("name")
        ]
        selected = {
            "title": data.get("title"),
            "desc": data.get("desc"),
            "request": data.get("request"),
            # 青云课题类岗位没有 desc/request，正文在 topicDetail/topicRequirement
            "topicDetail": data.get("topicDetail"),
            "topicRequirement": data.get("topicRequirement"),
            "workCityList": data.get("workCityList") or [],
            "recruitCityList": data.get("recruitCityList") or [],
            "tidName": data.get("tidName"),
            "projectName": data.get("projectName"),
            "recruitLabelName": data.get("recruitLabelName"),
            "recruitType": data.get("recruitType"),
            "techTagName": data.get("techTagName"),
            "introduction": data.get("introduction"),
            "projectInternDirections": data.get("projectInternDirections"),
            "subDirections": sub_directions,
        }
        return {"ok": True, "data": selected}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200], "data": {}}


def collect_tencent(date_str: str, details_limit: int | None = None) -> dict:
    """采集腾讯校招岗位列表与详情。"""
    session = make_session()
    allowed, robots_state = check_robots(
        session, "https://join.qq.com", "/api/v1/position/searchPosition"
    )
    if not allowed:
        raise RuntimeError("robots.txt 不允许采集腾讯岗位接口，已停止")

    payload = request_json(
        session,
        "POST",
        SOURCES["tencent_campus"]["list_api"],
        json={"keyword": "", "pageIndex": 1, "pageSize": 1000},
        timeout=60,
    )
    data = payload.get("data") or {}
    reported_count = int(data.get("count") or 0)
    positions = data.get("positionList") or []
    if reported_count > len(positions):
        print(
            f"[tencent] 警告：接口报告 {reported_count} 条，单页仅返回 {len(positions)} 条，"
            "可能存在未覆盖岗位"
        )
    if details_limit:
        positions = positions[:details_limit]

    detail_map: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as executor:
        futures = {
            executor.submit(_tencent_detail, item["postId"]): item["postId"]
            for item in positions
        }
        for future in as_completed(futures):
            post_id = futures[future]
            detail_map[post_id] = future.result()

    items = []
    success = 0
    for item in positions:
        detail_result = detail_map.get(item["postId"], {"ok": False, "data": {}})
        success += 1 if detail_result["ok"] else 0
        items.append(
            {
                "postId": item["postId"],
                "list": {
                    "positionTitle": item.get("positionTitle"),
                    "projectName": item.get("projectName"),
                    "recruitLabelName": item.get("recruitLabelName"),
                    "recruitType": item.get("recruitType"),
                    "positionFamily": item.get("positionFamily"),
                    "intentionBGDList": [
                        bg.get("name") for bg in (item.get("intentionBGDList") or [])
                    ],
                },
                "detail_status": "ok" if detail_result["ok"] else "failed",
                "detail_error": detail_result.get("error"),
                "detail": detail_result["data"],
            }
        )

    collected_at = iso_now()
    raw = {
        "source_id": "tencent_campus",
        "source_name": SOURCES["tencent_campus"]["source_name"],
        "company": SOURCES["tencent_campus"]["company"],
        "collected_at": collected_at,
        "robots_state": robots_state,
        "reported_count": reported_count,
        "collected_count": len(items),
        "detail_success": success,
        "detail_failed": len(items) - success,
        "items": items,
    }
    path = RAW_DIR / date_str / "tencent_campus.json"
    write_json(path, raw)
    print(
        f"[tencent] 采集完成：{len(items)} 条，详情成功 {success}，"
        f"失败 {len(items) - success} -> {path}"
    )
    return {
        "source_id": "tencent_campus",
        "count": len(items),
        "detail_success": success,
        "path": str(path),
        "collected_at": collected_at,
        "reported_count": reported_count,
    }


def _jd_plans(session: requests.Session) -> list[dict]:
    """读取京东校招项目计划列表。"""
    payload = request_json(
        session,
        "GET",
        SOURCES["jd_campus"]["list_api"],
        timeout=30,
    )
    projects = (payload.get("body") or {}).get("projectList") or []
    plans = []
    for project in projects:
        for group in project.get("groupList") or []:
            for plan in group.get("planMapList") or []:
                plans.append(
                    {
                        "planId": plan.get("id"),
                        "planName": plan.get("planName"),
                        "planType": project.get("type"),
                        "groupName": group.get("name"),
                    }
                )
    return plans


def _jd_positions(session: requests.Session, plan: dict) -> list[dict]:
    """读取单个京东计划下的全部岗位。"""
    body = {
        "pageSize": 1000,
        "pageIndex": 0,
        "parameter": {
            "planIdList": [plan["planId"]],
            "recommendChannelPositionVoList": [{"deptCode": ""}],
        },
    }
    payload = request_json(
        session,
        "POST",
        SOURCES["jd_campus"]["detail_api"],
        json=body,
        timeout=60,
    )
    items = []
    for group in payload.get("body") or []:
        for item in group.get("channelPositionVoList") or []:
            requirements = []
            seen = set()
            for requirement in item.get("requirementVoList") or []:
                city = requirement.get("workCity")
                bg = requirement.get("positionBg")
                key = (city, bg)
                if key in seen:
                    continue
                seen.add(key)
                requirements.append(
                    {
                        "workCity": city,
                        "positionBg": bg,
                        "education": requirement.get("education"),
                        "workYears": requirement.get("workYears"),
                        "toWorkTime": requirement.get("toWorkTime"),
                    }
                )
            items.append(
                {
                    "publishId": str(item.get("publishId")),
                    "reqId": item.get("reqId"),
                    "positionName": item.get("positionName"),
                    "jobDirection": item.get("jobDirection"),
                    "jobDirectionCode": item.get("jobDirectionCode"),
                    "workContent": item.get("workContent"),
                    "qualification": item.get("qualification"),
                    "publishTime": item.get("publishTime"),
                    "requirements": requirements,
                    "planId": plan["planId"],
                    "planName": plan["planName"],
                    "planType": plan["planType"],
                    "groupName": plan["groupName"],
                    # 明确丢弃 contacts、reportLeader 等可能含个人联系方式的字段
                }
            )
    return items


def collect_jd(date_str: str) -> dict:
    """采集京东校招全部计划的岗位，并按 publishId 去重。"""
    session = make_session()
    allowed, robots_state = check_robots(
        session, "https://campus.jd.com", "/api/wx/position/recommendPage"
    )
    if not allowed:
        raise RuntimeError("robots.txt 不允许采集京东岗位接口，已停止")

    plans = _jd_plans(session)
    merged: dict[str, dict] = {}
    for plan in plans:
        try:
            positions = _jd_positions(session, plan)
        except Exception as exc:  # noqa: BLE001
            print(f"[jd] 计划 {plan['planId']} 采集失败：{exc}")
            continue
        for item in positions:
            key = item["publishId"]
            if key in merged:
                merged[key]["plans"].append(
                    {"planId": plan["planId"], "planName": plan["planName"], "planType": plan["planType"]}
                )
                continue
            item["plans"] = [
                {"planId": plan["planId"], "planName": plan["planName"], "planType": plan["planType"]}
            ]
            merged[key] = item
        time.sleep(0.2)

    items = list(merged.values())
    collected_at = iso_now()
    raw = {
        "source_id": "jd_campus",
        "source_name": SOURCES["jd_campus"]["source_name"],
        "company": SOURCES["jd_campus"]["company"],
        "collected_at": collected_at,
        "robots_state": robots_state,
        "plans": plans,
        "collected_count": len(items),
        "items": items,
    }
    path = RAW_DIR / date_str / "jd_campus.json"
    write_json(path, raw)
    print(f"[jd] 采集完成：{len(items)} 条（{len(plans)} 个计划） -> {path}")
    return {
        "source_id": "jd_campus",
        "count": len(items),
        "plans": len(plans),
        "path": str(path),
        "collected_at": collected_at,
    }


def collect_all(date_str: str, only: list[str], details_limit: int | None = None) -> dict:
    """按来源执行采集，单个来源失败不影响其他来源。"""
    ensure_dirs()
    results = {}
    errors = {}
    for source_id in only:
        try:
            if source_id == "tencent_campus":
                results[source_id] = collect_tencent(date_str, details_limit)
            elif source_id == "jd_campus":
                results[source_id] = collect_jd(date_str)
            else:
                raise ValueError(f"未知来源: {source_id}")
        except Exception as exc:  # noqa: BLE001
            errors[source_id] = str(exc)
            print(f"[{source_id}] 采集失败：{exc}")

    # 合并写入当日采集清单，便于增量更新时追溯
    manifest_path = RAW_DIR / date_str / "_collect_manifest.json"
    previous = read_json(manifest_path) if manifest_path.exists() else {}
    previous = previous if isinstance(previous, dict) else {}
    previous_sources = previous.get("sources", {})
    previous_sources.update(results)
    write_json(
        manifest_path,
        {
            "date": date_str,
            "updated_at": iso_now(),
            "sources": previous_sources,
            "errors": errors,
        },
    )
    return {"results": results, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description="OfferPilot 公开校招岗位采集器")
    parser.add_argument("--source", default="all", help="all 或逗号分隔的来源 id")
    parser.add_argument("--date", default=today_str(), help="快照日期 YYYY-MM-DD")
    parser.add_argument(
        "--details-limit",
        type=int,
        default=None,
        help="仅采集前 N 条详情，用于调试；正式运行不要设置",
    )
    args = parser.parse_args()
    only = list(SOURCES) if args.source == "all" else [x.strip() for x in args.source.split(",")]
    outcome = collect_all(args.date, only, args.details_limit)
    if outcome["errors"] and not outcome["results"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
