# -*- coding: utf-8 -*-
"""把标准化样本与聚合统计写入 SQLite（仅使用标准库 sqlite3，不使用 SQLAlchemy）。

用法：
    python -m backend.scripts.job_market.load_sqlite

产物：backend/data/jobs/job_market.sqlite3 与 job_market_schema.sql
幂等：每次运行重建派生表内容，重复执行不会产生重复行。
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter

from .common import AGGREGATE_DIR, DATA_DIR, NORMALIZED_DIR, read_json, write_json
from .sources import SOURCES

DB_PATH = DATA_DIR / "job_market.sqlite3"
SCHEMA_PATH = DATA_DIR / "job_market_schema.sql"

SCHEMA_SQL = """
PRAGMA user_version = 1;

CREATE TABLE IF NOT EXISTS market_source (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    company TEXT NOT NULL,
    homepage TEXT,
    list_api TEXT,
    detail_api TEXT,
    robots_url TEXT,
    robots_decision TEXT,
    terms_risk TEXT,
    collected_at TEXT,
    posting_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS market_sample (
    sample_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_name TEXT,
    company TEXT,
    source_job_id TEXT NOT NULL,
    title TEXT NOT NULL,
    job_family_raw TEXT,
    job_family TEXT,
    recruitment_type TEXT,
    audience TEXT,
    primary_city TEXT,
    cities_json TEXT,
    education_required TEXT,
    majors_json TEXT,
    skills_json TEXT,
    publish_date TEXT,
    collected_at TEXT,
    first_seen_at TEXT,
    last_seen_at TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    text_available INTEGER NOT NULL DEFAULT 0,
    text_length INTEGER NOT NULL DEFAULT 0,
    source_page_url TEXT,
    source_url TEXT,
    raw_ref TEXT,
    UNIQUE (source_id, source_job_id)
);
CREATE INDEX IF NOT EXISTS idx_market_sample_family ON market_sample(job_family);
CREATE INDEX IF NOT EXISTS idx_market_sample_recruit ON market_sample(recruitment_type);
CREATE INDEX IF NOT EXISTS idx_market_sample_city ON market_sample(primary_city);
CREATE INDEX IF NOT EXISTS idx_market_sample_edu ON market_sample(education_required);
CREATE INDEX IF NOT EXISTS idx_market_sample_active ON market_sample(is_active);

CREATE TABLE IF NOT EXISTS market_sample_city (
    sample_id TEXT NOT NULL,
    city TEXT NOT NULL,
    city_rank INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sample_id, city)
);
CREATE INDEX IF NOT EXISTS idx_market_city_city ON market_sample_city(city);

CREATE TABLE IF NOT EXISTS market_sample_skill (
    sample_id TEXT NOT NULL,
    skill TEXT NOT NULL,
    PRIMARY KEY (sample_id, skill)
);
CREATE INDEX IF NOT EXISTS idx_market_skill_skill ON market_sample_skill(skill);

CREATE TABLE IF NOT EXISTS market_sample_major (
    sample_id TEXT NOT NULL,
    major TEXT NOT NULL,
    PRIMARY KEY (sample_id, major)
);

CREATE TABLE IF NOT EXISTS market_metric_meta (
    metric_key TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    unit TEXT,
    denominator INTEGER NOT NULL DEFAULT 0,
    sample_size INTEGER NOT NULL DEFAULT 0,
    source_counts_json TEXT,
    collected_min TEXT,
    collected_max TEXT,
    data_as_of TEXT,
    method TEXT,
    note TEXT,
    available INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS market_stat (
    metric_key TEXT NOT NULL,
    dimension TEXT NOT NULL,
    bucket_key TEXT NOT NULL,
    bucket_label TEXT,
    count INTEGER NOT NULL,
    denominator INTEGER NOT NULL,
    ratio REAL NOT NULL,
    sample_size INTEGER NOT NULL,
    source_counts_json TEXT,
    data_as_of TEXT NOT NULL,
    method TEXT,
    PRIMARY KEY (metric_key, bucket_key, data_as_of)
);
CREATE INDEX IF NOT EXISTS idx_market_stat_metric ON market_stat(metric_key, data_as_of);

CREATE TABLE IF NOT EXISTS market_meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE VIEW IF NOT EXISTS v_market_stats_latest AS
SELECT s.* FROM market_stat s
WHERE s.data_as_of = (SELECT value FROM market_meta WHERE key = 'data_as_of');
"""


def _load_jsonl(path):
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_all() -> dict:
    samples_path = NORMALIZED_DIR / "jobs_samples.jsonl"
    stats_path = AGGREGATE_DIR / "job_market_stats.json"
    if not samples_path.exists() or not stats_path.exists():
        raise RuntimeError("缺少标准化样本或聚合结果，请先运行 normalize 与 aggregate")

    samples = _load_jsonl(samples_path)
    stats = read_json(stats_path)
    active = [row for row in samples if row.get("is_active") == 1]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(SCHEMA_SQL.strip() + "\n", encoding="utf-8")

    connection = sqlite3.connect(DB_PATH)
    try:
        connection.executescript(SCHEMA_SQL)
        connection.execute("DELETE FROM market_source")
        connection.execute("DELETE FROM market_sample_city")
        connection.execute("DELETE FROM market_sample_skill")
        connection.execute("DELETE FROM market_sample_major")
        connection.execute("DELETE FROM market_sample")
        connection.execute("DELETE FROM market_metric_meta")
        connection.execute("DELETE FROM market_stat")
        connection.execute("DELETE FROM market_meta")

        for source_id, source in SOURCES.items():
            source_rows = [row for row in active if row["source_id"] == source_id]
            collected_at = max(
                (row.get("collected_at") for row in source_rows if row.get("collected_at")),
                default=None,
            )
            connection.execute(
                """
                INSERT INTO market_source
                (source_id, source_name, company, homepage, list_api, detail_api,
                 robots_url, robots_decision, terms_risk, collected_at, posting_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_id, source["source_name"], source["company"], source["homepage"],
                    source["list_api"], source["detail_api"], source["robots_url"],
                    source["robots_decision"], source["terms_risk"], collected_at,
                    len(source_rows),
                ),
            )

        for row in samples:
            connection.execute(
                """
                INSERT INTO market_sample
                (sample_id, source_id, source_name, company, source_job_id, title,
                 job_family_raw, job_family, recruitment_type, audience, primary_city,
                 cities_json, education_required, majors_json, skills_json, publish_date,
                 collected_at, first_seen_at, last_seen_at, is_active, text_available,
                 text_length, source_page_url, source_url, raw_ref)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["sample_id"], row["source_id"], row.get("source_name"), row.get("company"),
                    row["source_job_id"], row.get("title"), row.get("job_family_raw"),
                    row.get("job_family"), row.get("recruitment_type"), row.get("audience"),
                    row.get("primary_city"),
                    json.dumps(row.get("cities") or [], ensure_ascii=False),
                    row.get("education_required"),
                    json.dumps(row.get("majors") or [], ensure_ascii=False),
                    json.dumps(row.get("skills") or [], ensure_ascii=False),
                    row.get("publish_date"), row.get("collected_at"), row.get("first_seen_at"),
                    row.get("last_seen_at"), int(row.get("is_active") or 0),
                    int(bool(row.get("text_available"))), int(row.get("text_length") or 0),
                    row.get("source_page_url"), row.get("source_url"), row.get("raw_ref"),
                ),
            )
            for rank, city in enumerate(row.get("cities") or []):
                connection.execute(
                    "INSERT OR IGNORE INTO market_sample_city (sample_id, city, city_rank) VALUES (?, ?, ?)",
                    (row["sample_id"], city, rank),
                )
            for skill in row.get("skills") or []:
                connection.execute(
                    "INSERT OR IGNORE INTO market_sample_skill (sample_id, skill) VALUES (?, ?)",
                    (row["sample_id"], skill),
                )
            for major in row.get("majors") or []:
                connection.execute(
                    "INSERT OR IGNORE INTO market_sample_major (sample_id, major) VALUES (?, ?)",
                    (row["sample_id"], major),
                )

        for metric_key, metric in stats["metrics"].items():
            source_counts = json.dumps(metric.get("source_counts") or {}, ensure_ascii=False)
            collected = metric.get("collected_range") or {}
            connection.execute(
                """
                INSERT INTO market_metric_meta
                (metric_key, label, unit, denominator, sample_size, source_counts_json,
                 collected_min, collected_max, data_as_of, method, note, available)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    metric_key, metric.get("label", metric_key), metric.get("unit"),
                    int(metric.get("denominator") or 0), int(metric.get("sample_size") or 0),
                    source_counts, collected.get("min"), collected.get("max"),
                    stats.get("data_as_of"), metric.get("method"), metric.get("note", ""),
                    0 if metric.get("available") is False else 1,
                ),
            )
            for bucket in metric.get("buckets") or []:
                connection.execute(
                    """
                    INSERT INTO market_stat
                    (metric_key, dimension, bucket_key, bucket_label, count, denominator,
                     ratio, sample_size, source_counts_json, data_as_of, method)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        metric_key, metric_key, bucket["key"], bucket.get("label", bucket["key"]),
                        int(bucket["count"]), int(metric.get("denominator") or 0),
                        float(bucket.get("ratio") or 0), int(metric.get("sample_size") or 0),
                        source_counts, stats.get("data_as_of"), metric.get("method"),
                    ),
                )

        meta = {
            "schema_version": stats.get("schema_version", "1.0"),
            "data_as_of": stats.get("data_as_of"),
            "generated_at": stats.get("generated_at"),
            "sample_size": str(len(active)),
            "total_samples": str(len(samples)),
            "text_available_samples": str(stats["overview"]["text_available_samples"]),
            "city_pairs": str(stats["overview"]["city_pairs"]),
            "source_count": str(len(stats["overview"]["source_counts"])),
        }
        for key, value in meta.items():
            connection.execute(
                "INSERT INTO market_meta (key, value) VALUES (?, ?)", (key, value)
            )
        connection.commit()
    finally:
        connection.close()

    summary = {
        "database": str(DB_PATH),
        "schema": str(SCHEMA_PATH),
        "active_samples": len(active),
        "total_samples": len(samples),
        "stats_buckets": sum(len(m.get("buckets") or []) for m in stats["metrics"].values()),
        "data_as_of": stats.get("data_as_of"),
    }
    write_json(DATA_DIR / "load_report.json", summary)
    print(
        f"[sqlite] 完成：{summary['active_samples']} 条活跃样本，"
        f"{summary['stats_buckets']} 个统计桶 -> {DB_PATH}"
    )
    return summary


def main() -> int:
    load_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
