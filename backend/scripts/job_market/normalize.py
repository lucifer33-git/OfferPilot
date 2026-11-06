"""把原始快照标准化为统一岗位样本。

用法：
    python -m backend.scripts.job_market.normalize

产物：
    backend/data/jobs/normalized/jobs_samples.jsonl
    backend/data/jobs/normalized/jobs_samples.csv
    backend/data/jobs/normalized/normalize_report.json

增量逻辑：
- 读取 raw/ 下所有日期快照，按 sample_id 合并；
- first_seen_at 取最早一次出现，last_seen_at 取最近一次出现；
- 只有在“该来源最新快照”中仍出现的样本标记为 is_active=1。
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

from .common import (
    CST,
    NORMALIZED_DIR,
    RAW_DIR,
    ensure_dirs,
    iso_now,
    read_json,
    rel_to_data,
    write_json,
)
from .sources import SOURCES
from .taxonomy import (
    classify_job_family,
    classify_recruitment,
    extract_education,
    extract_majors,
    extract_skills,
    normalize_city,
)

CSV_COLUMNS = [
    "sample_id",
    "source_id",
    "source_name",
    "company",
    "source_job_id",
    "title",
    "job_family_raw",
    "job_family",
    "recruitment_type",
    "audience",
    "primary_city",
    "cities",
    "education_required",
    "majors",
    "skills",
    "publish_date",
    "collected_at",
    "first_seen_at",
    "last_seen_at",
    "is_active",
    "text_available",
    "text_length",
    "source_page_url",
    "source_url",
    "raw_ref",
]


def _sample_id(source_id: str, job_id: str) -> str:
    """基于来源 + 岗位 ID 生成稳定主键，保证重复运行不漂移。"""
    raw = f"{source_id}:{job_id}".encode()
    return hashlib.sha1(raw).hexdigest()[:16]


def _jd_publish_date(value) -> str | None:
    """京东 publishTime 为毫秒时间戳，转换为北京时间日期。"""
    if not value:
        return None
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=CST).date().isoformat()
    except (ValueError, TypeError, OSError):
        return None


def _get_text(value) -> str:
    """把可能为 None 的文本字段统一成字符串。"""
    return str(value or "").strip()


def _normalize_tencent(item: dict, source: dict) -> dict:
    """标准化单条腾讯岗位。"""
    job_id = str(item.get("postId"))
    listing = item.get("list") or {}
    detail = item.get("detail") or {}
    title = _get_text(detail.get("title") or listing.get("positionTitle")) or "未命名岗位"
    raw_category = detail.get("tidName")
    labels = [
        detail.get("projectName"),
        detail.get("recruitLabelName"),
        detail.get("recruitType"),
        listing.get("projectName"),
        listing.get("recruitLabelName"),
        listing.get("recruitType"),
    ]
    recruitment_type, audience = classify_recruitment(labels)
    cities = [
        normalize_city(city)
        for city in (detail.get("workCityList") or [])
        if normalize_city(city) != "未标注"
    ]
    cities = list(dict.fromkeys(cities))
    primary_city = cities[0] if cities else "未标注"
    text = " ".join(
        part
        for part in (
            _get_text(detail.get("desc")),
            _get_text(detail.get("request")),
            _get_text(detail.get("topicDetail")),
            _get_text(detail.get("topicRequirement")),
        )
        if part
    )
    education = extract_education(text)
    return {
        "sample_id": _sample_id("tencent_campus", job_id),
        "source_id": "tencent_campus",
        "source_name": source["source_name"],
        "company": source["company"],
        "source_job_id": job_id,
        "title": title,
        "job_family_raw": raw_category,
        "job_family": classify_job_family(raw_category, title),
        "recruitment_type": recruitment_type,
        "audience": audience,
        "primary_city": primary_city,
        "cities": cities,
        "education_required": education,
        "majors": extract_majors(text),
        "skills": extract_skills(text),
        "publish_date": None,
        "text_available": bool(text),
        "text_length": len(text),
        "source_page_url": source["homepage"],
        "source_url": f"{source['detail_api']}?postId={job_id}",
    }


def _normalize_jd(item: dict, source: dict) -> dict:
    """标准化单条京东岗位。"""
    job_id = str(item.get("publishId"))
    title = _get_text(item.get("positionName")) or "未命名岗位"
    raw_category = item.get("jobDirection")
    plans = item.get("plans") or []
    labels = [item.get("planType"), item.get("planName"), item.get("groupName")]
    labels.extend(plan.get("planType") for plan in plans)
    labels.extend(plan.get("planName") for plan in plans)
    recruitment_type, audience = classify_recruitment(labels)
    cities = []
    for requirement in item.get("requirements") or []:
        city = normalize_city(requirement.get("workCity"))
        if city != "未标注" and city not in cities:
            cities.append(city)
    primary_city = cities[0] if cities else "未标注"
    text = " ".join(
        part
        for part in (
            _get_text(item.get("workContent")),
            _get_text(item.get("qualification")),
        )
        if part
    )
    education = extract_education(text)
    return {
        "sample_id": _sample_id("jd_campus", job_id),
        "source_id": "jd_campus",
        "source_name": source["source_name"],
        "company": source["company"],
        "source_job_id": job_id,
        "title": title,
        "job_family_raw": raw_category,
        "job_family": classify_job_family(raw_category, title),
        "recruitment_type": recruitment_type,
        "audience": audience,
        "primary_city": primary_city,
        "cities": cities,
        "education_required": education,
        "majors": extract_majors(text),
        "skills": extract_skills(text),
        "publish_date": _jd_publish_date(item.get("publishTime")),
        "text_available": bool(text),
        "text_length": len(text),
        "source_page_url": source["homepage"],
        "source_url": source["homepage"],
    }


def _normalize_item(source_id: str, item: dict) -> dict:
    """按来源分派标准化函数。"""
    source = SOURCES[source_id]
    if source_id == "tencent_campus":
        return _normalize_tencent(item, source)
    if source_id == "jd_campus":
        return _normalize_jd(item, source)
    raise ValueError(f"未知来源: {source_id}")


def _iter_snapshots() -> list[Path]:
    """返回所有原始快照文件，按采集时间升序。"""
    paths = []
    for path in RAW_DIR.glob("*/*.json"):
        if path.name.startswith("_"):
            continue
        if path.stem not in SOURCES:
            continue
        paths.append(path)
    return sorted(paths)


def normalize_all() -> dict:
    """合并全部快照并输出标准化样本。"""
    ensure_dirs()
    snapshots = _iter_snapshots()
    if not snapshots:
        raise RuntimeError("raw/ 下没有可用快照，请先运行 collect")

    records: dict[str, dict] = {}
    snapshot_meta = []
    latest_by_source: dict[str, str] = {}

    for path in snapshots:
        payload = read_json(path)
        source_id = payload.get("source_id") or path.stem
        if source_id not in SOURCES:
            continue
        collected_at = payload.get("collected_at") or iso_now()
        latest_by_source[source_id] = max(
            latest_by_source.get(source_id, ""), collected_at
        )
        items = payload.get("items") or []
        snapshot_meta.append(
            {
                "source_id": source_id,
                "path": rel_to_data(path),
                "collected_at": collected_at,
                "count": len(items),
            }
        )
        for item in items:
            job_id = None
            if source_id == "tencent_campus":
                job_id = item.get("postId")
            elif source_id == "jd_campus":
                job_id = item.get("publishId")
            if job_id is None:
                continue
            key = _sample_id(source_id, str(job_id))
            record = records.get(key)
            if record is None:
                record = {
                    "sample_id": key,
                    "source_id": source_id,
                    "first_seen_at": collected_at,
                    "last_seen_at": collected_at,
                    "latest_payload": item,
                    "latest_raw_ref": rel_to_data(path),
                }
                records[key] = record
            else:
                # 最新快照覆盖旧快照，但保留首次出现时间
                if collected_at >= record["last_seen_at"]:
                    record["last_seen_at"] = collected_at
                    record["latest_payload"] = item
                    record["latest_raw_ref"] = rel_to_data(path)

    normalized = []
    for record in records.values():
        sample = _normalize_item(record["source_id"], record["latest_payload"])
        sample.update(
            {
                "collected_at": record["last_seen_at"],
                "first_seen_at": record["first_seen_at"],
                "last_seen_at": record["last_seen_at"],
                "is_active": (
                    1 if record["last_seen_at"] == latest_by_source.get(record["source_id"]) else 0
                ),
                "raw_ref": record["latest_raw_ref"],
            }
        )
        normalized.append(sample)

    normalized.sort(key=lambda row: (row["source_id"], row["job_family"], row["title"]))
    _write_outputs(normalized)

    active = [row for row in normalized if row["is_active"] == 1]
    report = {
        "generated_at": iso_now(),
        "snapshot_count": len(snapshots),
        "snapshots": snapshot_meta,
        "total_samples": len(normalized),
        "active_samples": len(active),
        "inactive_samples": len(normalized) - len(active),
        "text_available_samples": sum(1 for row in active if row["text_available"]),
        "by_source": {
            source_id: {
                "active": sum(
                    1 for row in active if row["source_id"] == source_id
                ),
                "total": sum(
                    1 for row in normalized if row["source_id"] == source_id
                ),
            }
            for source_id in SOURCES
        },
    }
    write_json(NORMALIZED_DIR / "normalize_report.json", report)
    print(
        f"[normalize] 完成：总样本 {len(normalized)}，活跃 {len(active)}，"
        f"有文本 {report['text_available_samples']}"
    )
    return report


def _write_outputs(rows: list[dict]) -> None:
    """写出 JSONL 与 CSV。"""
    jsonl_path = NORMALIZED_DIR / "jobs_samples.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    csv_path = NORMALIZED_DIR / "jobs_samples.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            output = dict(row)
            for key in ("cities", "majors", "skills"):
                output[key] = "|".join(output.get(key) or [])
            writer.writerow({key: output.get(key) for key in CSV_COLUMNS})


def main() -> int:
    normalize_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
