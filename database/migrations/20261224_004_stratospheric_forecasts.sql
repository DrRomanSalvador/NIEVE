-- Immutable NOAA GFS 10 hPa global stratospheric forecast diagnostics.
CREATE TABLE IF NOT EXISTS stratospheric_forecast_run (
    id BIGSERIAL PRIMARY KEY,
    source_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    stream TEXT NOT NULL,
    product_type TEXT NOT NULL,
    run_issued_at TIMESTAMPTZ NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL,
    source_url TEXT NOT NULL,
    transport_mirror TEXT NOT NULL,
    raw_sha256 CHAR(64) NOT NULL,
    raw_bytes BIGINT NOT NULL CHECK (raw_bytes > 0),
    license_status TEXT NOT NULL,
    attribution TEXT NOT NULL,
    spatial_support TEXT NOT NULL,
    UNIQUE (source_id, model_id, stream, product_type, run_issued_at, raw_sha256)
);
CREATE TABLE IF NOT EXISTS stratospheric_forecast_value (
    id BIGSERIAL PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES stratospheric_forecast_run(id) ON DELETE CASCADE,
    lead_hours INTEGER NOT NULL CHECK (lead_hours >= 0),
    valid_at TIMESTAMPTZ NOT NULL,
    parameter TEXT NOT NULL CHECK (parameter IN ('u','t','z','z_wave2')),
    level_hpa INTEGER NOT NULL CHECK (level_hpa = 10),
    latitude_deg DOUBLE PRECISION NOT NULL CHECK (latitude_deg = 60.0),
    value DOUBLE PRECISION NOT NULL,
    units TEXT NOT NULL,
    diagnostic TEXT NOT NULL,
    n_grid_points INTEGER NOT NULL CHECK (n_grid_points >= 300),
    longitude_coverage_deg DOUBLE PRECISION NOT NULL CHECK (longitude_coverage_deg >= 359.0),
    UNIQUE (run_id, lead_hours, parameter)
);
CREATE INDEX IF NOT EXISTS ix_stratospheric_forecast_value_valid
    ON stratospheric_forecast_value(valid_at, parameter);
