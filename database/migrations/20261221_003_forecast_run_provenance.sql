-- Link each forecast run to the immutable weather snapshot used to create it.
CREATE TABLE IF NOT EXISTS forecast_run_provenance (
    run_id bigint PRIMARY KEY REFERENCES forecast_run(id) ON DELETE CASCADE,
    weather_snapshot_sha256 char(64) REFERENCES weather_snapshot(snapshot_sha256) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS forecast_run_provenance_snapshot_idx
    ON forecast_run_provenance (weather_snapshot_sha256);
