CREATE TABLE IF NOT EXISTS nwp_forecast_run (
    id bigserial PRIMARY KEY,
    source_id text NOT NULL,
    model_id text NOT NULL,
    model_family text NOT NULL,
    stream text NOT NULL,
    product_type text NOT NULL,
    dependence_group text NOT NULL,
    run_issued_at timestamptz NOT NULL,
    retrieved_at timestamptz NOT NULL,
    grid_resolution_degrees double precision NOT NULL CHECK (grid_resolution_degrees > 0),
    source_url text NOT NULL,
    transport_mirror text NOT NULL DEFAULT 'google' CHECK (transport_mirror IN ('aws', 'google', 'azure', 'ecmwf')),
    raw_sha256 char(64) NOT NULL CHECK (raw_sha256 ~ '^[0-9a-f]{64}$'),
    raw_bytes bigint NOT NULL CHECK (raw_bytes > 0),
    license_status text NOT NULL,
    attribution text NOT NULL,
    UNIQUE (source_id, model_id, stream, product_type, run_issued_at, raw_sha256)
);
CREATE TABLE IF NOT EXISTS nwp_forecast_value (
    id bigserial PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES nwp_forecast_run(id),
    member_id text NOT NULL,
    parameter text NOT NULL,
    step_start_hours integer NOT NULL CHECK (step_start_hours >= 0),
    step_end_hours integer NOT NULL CHECK (step_end_hours >= step_start_hours),
    step_range text,
    valid_at timestamptz NOT NULL,
    value double precision NOT NULL,
    units text NOT NULL,
    grid_latitude double precision NOT NULL CHECK (grid_latitude BETWEEN -90 AND 90),
    grid_longitude double precision NOT NULL CHECK (grid_longitude BETWEEN -180 AND 180),
    grid_distance_km double precision NOT NULL CHECK (grid_distance_km BETWEEN 0 AND 25),
    spatial_support text NOT NULL,
    level_type text NOT NULL,
    UNIQUE (run_id, member_id, parameter, step_start_hours, step_end_hours)
);
CREATE INDEX IF NOT EXISTS nwp_forecast_run_cycle_idx
    ON nwp_forecast_run (model_id, run_issued_at DESC);
CREATE INDEX IF NOT EXISTS nwp_forecast_value_valid_idx
    ON nwp_forecast_value (parameter, valid_at);
CREATE INDEX IF NOT EXISTS nwp_forecast_value_run_idx
    ON nwp_forecast_value (run_id, parameter, step_end_hours);

ALTER TABLE nwp_forecast_run ADD COLUMN IF NOT EXISTS transport_mirror text NOT NULL DEFAULT 'google' CHECK (transport_mirror IN ('aws', 'google', 'azure', 'ecmwf'));
