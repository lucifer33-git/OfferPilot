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
