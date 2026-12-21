-- Preserve the exact weather snapshot used to create each persisted prediction run.
ALTER TABLE forecast_run
    ADD COLUMN IF NOT EXISTS weather_snapshot_sha256 char(64)
    REFERENCES weather_snapshot(snapshot_sha256) ON DELETE RESTRICT;
CREATE INDEX IF NOT EXISTS forecast_run_snapshot_idx
    ON forecast_run (weather_snapshot_sha256);
