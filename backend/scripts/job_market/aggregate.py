# -*- coding: utf-8 -*-
"""基于标准化样本生成可追溯的市场统计。

用法：
    python -m backend.scripts.job_market.aggregate

产物：backend/data/jobs/aggregates/job_market_stats.json
每一项统计都带 denominator、sample_size、来源构成、采集时间与统计方法。
"""
from __future__ import annotations

import json
from collections import Counter

from .common import AGGREGATE_DIR, NORMALIZED_DIR, iso_now, write_json


def _load_active() -> list[dict]:
    """读取标准化 JSONL，只保留最新快照中仍有效的样本。"""
    path = NORMALIZED_DIR / "jobs_samples.jsonl"
    if not path.exists():
        raise RuntimeError("缺少标准化样本，请先运行 normalize")
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("is_active") == 1:
                rows.append(row)
    return rows


def _source_counts(rows: list[dict]) -> dict[str, int]:
    return dict(Counter(row["source_id"] for row in rows))


def _collected_range(rows: list[dict]) -> dict[str, str | None]:
    values = [row.get("collected_at") for row in rows if row.get("collected_at")]
    if not values:
        return {"min": None, "max": None}
    return {"min": min(values), "max": max(values)}


def _buckets(counter: Counter, denominator: int) -> list[dict]:
    if denominator <= 0:
        return []
    return [
        {
            "key": key,
            "label": key,
            "count": count,
            "ratio": round(count / denominator, 4),
        }
        for key, count in counter.most_common()
    ]


def _metric(
    key: str,
    label: str,
    rows: list[dict],
    counter: Counter,
    denominator: int,
    unit: str,
    method: str,
    *,
    sample_size: int | None = None,
    note: str = "",
) -> dict:
    return {
        "key": key,
        "label": label,
        "unit": unit,
        "denominator": denominator,
        "sample_size": denominator if sample_size is None else sample_size,
        "source_counts": _source_counts(rows),
        "collected_range": _collected_range(rows),
        "method": method,
        "note": note,
        "buckets": _buckets(counter, denominator),
    }


def aggregate_all() -> dict:
    rows = _load_active()
    if not rows:
        raise RuntimeError("没有活跃样本，无法统计")

    data_as_of = max(
        (row.get("collected_at") for row in rows if row.get("collected_at")),
        default=iso_now(),
    )
    text_rows = [row for row in rows if row.get("text_available")]

    metrics = {}
    metrics["job_family"] = _metric(
        "job_family",
        "岗位类型分布",
        rows,
        Counter(row["job_family"] for row in rows),
        len(rows),
        "岗位条目",
        "按来源岗位分类（腾讯 tidName、京东 jobDirection）归一化；缺失时用标题关键词兜底。",
    )
    metrics["recruitment_type"] = _metric(
        "recruitment_type",
        "实习 / 全职占比",
        rows,
        Counter(row["recruitment_type"] for row in rows),
        len(rows),
        "岗位条目",
        "依据来源项目/计划名称中的“实习/应届”标签判定；无法判定记入 unknown。",
    )
    metrics["audience"] = _metric(
        "audience",
        "招聘人群",
        rows,
        Counter(row["audience"] for row in rows),
        len(rows),
        "岗位条目",
        "校招全职记为应届毕业生，实习记为在校生（实习）；本次来源不含社招。",
    )
    metrics["company"] = _metric(
        "company",
        "企业分布",
        rows,
        Counter(row["company"] for row in rows),
        len(rows),
        "岗位条目",
        "按采集来源所属企业统计，仅代表样本企业，不代表全市场。",
    )

    education_counter = Counter(row["education_required"] for row in rows)
    explicit = [row for row in rows if row["education_required"] != "未提及"]
    metrics["education"] = _metric(
        "education",
        "学历要求",
        rows,
        education_counter,
        len(rows),
        "岗位条目",
        "从岗位要求文本抽取最低学历门槛；未写学历的保留为“未提及”，不做推断。",
        note="explicit_buckets 仅统计明确写出学历的样本。",
    )
    metrics["education"]["explicit_denominator"] = len(explicit)
    metrics["education"]["explicit_buckets"] = _buckets(
        Counter(row["education_required"] for row in explicit), len(explicit)
    )

    city_counter = Counter()
    city_rows = 0
    primary_counter = Counter()
    for row in rows:
        cities = row.get("cities") or []
        if cities:
            city_rows += 1
        for city in cities:
            city_counter[city] += 1
        primary_counter[row.get("primary_city") or "未标注"] += 1
    city_denominator = sum(city_counter.values())
    metrics["city"] = _metric(
        "city",
        "城市分布（岗位-城市对）",
        [row for row in rows if row.get("cities")],
        city_counter,
        city_denominator,
        "岗位-城市对",
        "一个岗位可写多个工作城市，按“岗位-城市对”计数；分母为城市提及总数，非岗位数。",
        sample_size=city_rows,
        note=f"涉及城市的岗位 {city_rows} 条，城市提及 {city_denominator} 次。",
    )
    metrics["primary_city"] = _metric(
        "primary_city",
        "城市分布（首列城市）",
        rows,
        primary_counter,
        len(rows),
        "岗位条目",
        "取岗位城市列表的第一个城市作为主城市；多城市岗位只计一次。",
    )

    skill_counter = Counter()
    major_counter = Counter()
    for row in text_rows:
        for skill in row.get("skills") or []:
            skill_counter[skill] += 1
        for major in row.get("majors") or []:
            major_counter[major] += 1
    metrics["skills"] = _metric(
        "skills",
        "技能要求频次",
        text_rows,
        skill_counter,
        len(text_rows),
        "有文本岗位",
        "按岗位是否显式提及技能计数（每岗位每技能最多 1 次）；分母为有岗位描述/要求文本的样本。",
    )
    metrics["majors"] = _metric(
        "majors",
        "面向专业（大类）",
        text_rows,
        major_counter,
        len(text_rows),
        "有文本岗位",
        "仅当文本出现“专业/学科/背景”等上下文时匹配专业大类；一个岗位可命中多个大类，占比不可相加。",
    )
    metrics["salary"] = {
        "key": "salary",
        "label": "薪资区间分布",
        "available": False,
        "sample_size": 0,
        "denominator": 0,
        "reason": "腾讯、京东校招公开岗位均未提供薪资字段；不做事后估算，避免编造数据。",
        "method": "未统计",
    }

    overview = {
        "total_active_samples": len(rows),
        "text_available_samples": len(text_rows),
        "source_counts": _source_counts(rows),
        "company_counts": dict(Counter(row["company"] for row in rows)),
        "distinct_titles": len({(row["company"], row["title"]) for row in rows}),
        "city_postings": city_rows,
        "city_pairs": city_denominator,
        "collected_range": _collected_range(rows),
        "data_as_of": data_as_of,
    }
    payload = {
        "schema_version": "1.0",
        "generated_at": iso_now(),
        "data_as_of": data_as_of,
        "overview": overview,
        "metrics": metrics,
        "sources": {
            source_id: {
                "count": sum(1 for row in rows if row["source_id"] == source_id),
                "collected_at": max(
                    (row["collected_at"] for row in rows if row["source_id"] == source_id),
                    default=None,
                ),
            }
            for source_id in {row["source_id"] for row in rows}
        },
    }
    write_json(AGGREGATE_DIR / "job_market_stats.json", payload)
    print(
        f"[aggregate] 完成：活跃样本 {len(rows)}，有文本 {len(text_rows)}，"
        f"数据截至 {data_as_of}"
    )
    return payload


def main() -> int:
    aggregate_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
