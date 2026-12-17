-- ERHIN/MITECO historical evidence: immutable artifact provenance + typed observation records.
-- Additive only, not applied automatically. Production apply needs MIGRATE_CONFIRM=I_HAVE_A_BACKUP.
-- Rollback: database/rollbacks/20261217_002_erhin_historical_provenance.down.sql (ephemeral DBs only).
CREATE TABLE IF NOT EXISTS erhin_source_artifact (
    sha256 CHAR(64) PRIMARY KEY CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    source_url TEXT NOT NULL,
    discovered_from TEXT,
    evidence_category TEXT NOT NULL CHECK (evidence_category IN (
        'FIELD_OBSERVATION', 'TELEMETRY', 'CARTOGRAPHIC_INVENTORY', 'SATELLITE_REMOTE_SENSING',
        'MODELLED_ASTER_VAFN', 'DERIVED_REPORT', 'GLACIER_MONITORING', 'PROGRAM_DOCUMENTATION',
        'CATALOG_PAGE', 'UNCLASSIFIED_DOCUMENT')),
    size_bytes BIGINT NOT NULL CHECK (size_bytes > 0),
    content_type TEXT,
    retrieved_at TIMESTAMPTZ NOT NULL,
    valid_period_text TEXT,
    licence_json JSONB,
    parser_name TEXT NOT NULL,
    parser_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    parse_summary_json JSONB,
    qc_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    inserted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS erhin_source_artifact_url_idx ON erhin_source_artifact (source_url);
CREATE INDEX IF NOT EXISTS erhin_source_artifact_category_idx ON erhin_source_artifact (evidence_category);

-- Blocked or failed acquisition attempts are evidence too, with the exact blocker and no bytes.
CREATE TABLE IF NOT EXISTS erhin_acquisition_attempt (
    id BIGSERIAL PRIMARY KEY,
    source_url TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('BLOCKED', 'FAILED')),
    blocker TEXT NOT NULL,
    attempted_at TIMESTAMPTZ NOT NULL,
    UNIQUE (source_url, status, blocker, attempted_at)
);

-- Typed observation rows. Raw value and special code are preserved next to the normalised value.
CREATE TABLE IF NOT EXISTS erhin_observation (
    id BIGSERIAL PRIMARY KEY,
    artifact_sha256 CHAR(64) NOT NULL REFERENCES erhin_source_artifact (sha256),
    evidence_category TEXT NOT NULL CHECK (evidence_category IN (
        'FIELD_OBSERVATION', 'TELEMETRY', 'SATELLITE_REMOTE_SENSING', 'MODELLED_ASTER_VAFN', 'DERIVED_REPORT')),
    basin TEXT,
    station TEXT,
    station_name_variants JSONB NOT NULL DEFAULT '[]'::jsonb,
    variable TEXT NOT NULL,
    observed_on DATE,
    period_start DATE,
    period_end DATE,
    raw_value TEXT,
    special_code TEXT,
    value_normalised DOUBLE PRECISION,
    unit_normalised TEXT,
    unit_raw TEXT,
    method TEXT,
    crs TEXT,
    qc_flag TEXT,
    notes TEXT,
    conflict_group TEXT,
    record_key CHAR(64) NOT NULL,
    UNIQUE (artifact_sha256, record_key)
);
CREATE INDEX IF NOT EXISTS erhin_observation_station_idx ON erhin_observation (station, observed_on);
