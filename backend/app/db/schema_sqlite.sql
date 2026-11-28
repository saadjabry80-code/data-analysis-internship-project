-- Portable schema (SQLite flavour). Mirrors alembic/versions/0001_initial.py (PostgreSQL).
-- Used by the test-suite and by the optional local SQLite mode.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS countries (
    code        VARCHAR(2) PRIMARY KEY,
    name        TEXT NOT NULL,
    iso3        VARCHAR(3)
);

CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dataset_imports (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    filename          TEXT NOT NULL,
    source_type       VARCHAR(16) NOT NULL,
    file_type         VARCHAR(16),
    encoding          VARCHAR(32),
    country_hint      VARCHAR(2),
    status            VARCHAR(16) NOT NULL DEFAULT 'pending',
    original_path     TEXT,
    cleaned_path      TEXT,
    column_mapping    TEXT,
    rows_in           INTEGER,
    rows_retained     INTEGER,
    rows_removed      INTEGER,
    rows_modified     INTEGER,
    removed_by_reason TEXT,
    error             TEXT,
    created_at        TIMESTAMP NOT NULL,
    finished_at       TIMESTAMP
);

CREATE TABLE IF NOT EXISTS api_collections (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    country       VARCHAR(2) NOT NULL,
    category_id   INTEGER,
    requested_at  TIMESTAMP NOT NULL,
    status        VARCHAR(16) NOT NULL,
    items         INTEGER DEFAULT 0,
    pages         INTEGER DEFAULT 0,
    quota_units   INTEGER DEFAULT 0,
    error         TEXT
);

CREATE TABLE IF NOT EXISTS videos (
    video_id          VARCHAR(32) PRIMARY KEY,
    title             TEXT NOT NULL,
    channel_title     TEXT,
    category_id       INTEGER REFERENCES categories(id),
    description       TEXT,
    tags              TEXT,
    published_at      TIMESTAMP,
    thumbnail_url     TEXT,
    duration_seconds  INTEGER,
    language          VARCHAR(8),
    first_ingested_at TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_videos_category ON videos(category_id);

CREATE TABLE IF NOT EXISTS video_snapshots (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id       VARCHAR(32) NOT NULL REFERENCES videos(video_id) ON DELETE CASCADE,
    country        VARCHAR(2) NOT NULL REFERENCES countries(code),
    trending_date  DATE NOT NULL,
    collected_at   TIMESTAMP NOT NULL,
    views          BIGINT NOT NULL,
    likes          BIGINT,
    comments       BIGINT,
    source_type    VARCHAR(16) NOT NULL,
    import_id      INTEGER REFERENCES dataset_imports(id) ON DELETE SET NULL,
    collection_id  INTEGER REFERENCES api_collections(id) ON DELETE SET NULL,
    CONSTRAINT uq_snapshot UNIQUE (video_id, country, trending_date, source_type)
);
CREATE INDEX IF NOT EXISTS ix_snap_country_date ON video_snapshots(country, trending_date);
CREATE INDEX IF NOT EXISTS ix_snap_date ON video_snapshots(trending_date);
CREATE INDEX IF NOT EXISTS ix_snap_video ON video_snapshots(video_id);
CREATE INDEX IF NOT EXISTS ix_snap_source ON video_snapshots(source_type);

CREATE TABLE IF NOT EXISTS sentiment_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id    VARCHAR(32) NOT NULL REFERENCES videos(video_id) ON DELETE CASCADE,
    field       VARCHAR(16) NOT NULL,
    model       VARCHAR(128) NOT NULL,
    language    VARCHAR(8),
    label       VARCHAR(16) NOT NULL,
    score       REAL,
    is_primary  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMP NOT NULL,
    CONSTRAINT uq_sentiment UNIQUE (video_id, field, model)
);
CREATE INDEX IF NOT EXISTS ix_sent_primary ON sentiment_results(video_id, field, is_primary);

CREATE TABLE IF NOT EXISTS processing_logs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    import_id      INTEGER REFERENCES dataset_imports(id) ON DELETE CASCADE,
    collection_id  INTEGER REFERENCES api_collections(id) ON DELETE CASCADE,
    step           VARCHAR(32) NOT NULL,
    level          VARCHAR(16) NOT NULL,
    message        TEXT NOT NULL,
    affected_rows  INTEGER DEFAULT 0,
    created_at     TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_logs_import ON processing_logs(import_id);

CREATE TABLE IF NOT EXISTS report_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    filters     TEXT,
    status      VARCHAR(16) NOT NULL,
    file_path   TEXT,
    size_bytes  INTEGER,
    error       TEXT,
    created_at  TIMESTAMP NOT NULL
);
