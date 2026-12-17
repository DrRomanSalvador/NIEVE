CREATE EXTENSION IF NOT EXISTS postgis;
CREATE TABLE IF NOT EXISTS resort(id text PRIMARY KEY,name text NOT NULL CHECK(id IN ('formigal','panticosa')));
CREATE TABLE IF NOT EXISTS piste(
    id text PRIMARY KEY,
    resort_id text NOT NULL REFERENCES resort(id),
    sector text NOT NULL,
    official_name text NOT NULL,
    difficulty text,
    upper_m integer,
    lower_m integer,
    cota_max_m integer,
    cota_min_m integer,
    length_m double precision,
    elevation_source text,
    length_source text,
    geometry_source text NOT NULL DEFAULT 'not_available',
    elevation_status text NOT NULL DEFAULT 'unverified_proxy',
    length_status text NOT NULL DEFAULT 'unverified_proxy',
    geometry_status text NOT NULL DEFAULT 'unverified_proxy',
    geom geometry(LineString,4326)
);
ALTER TABLE piste ADD COLUMN IF NOT EXISTS cota_max_m integer;
ALTER TABLE piste ADD COLUMN IF NOT EXISTS cota_min_m integer;
ALTER TABLE piste ADD COLUMN IF NOT EXISTS length_m double precision;
ALTER TABLE piste ALTER COLUMN length_m TYPE double precision USING length_m::double precision;
ALTER TABLE piste ADD COLUMN IF NOT EXISTS elevation_source text;
ALTER TABLE piste ADD COLUMN IF NOT EXISTS length_source text;
ALTER TABLE piste ADD COLUMN IF NOT EXISTS geometry_source text NOT NULL DEFAULT 'not_available';
ALTER TABLE piste ADD COLUMN IF NOT EXISTS elevation_status text NOT NULL DEFAULT 'unverified_proxy';
ALTER TABLE piste ADD COLUMN IF NOT EXISTS length_status text NOT NULL DEFAULT 'unverified_proxy';
ALTER TABLE piste ADD COLUMN IF NOT EXISTS geometry_status text NOT NULL DEFAULT 'unverified_proxy';
ALTER TABLE piste ADD COLUMN IF NOT EXISTS geom geometry(LineString,4326);
ALTER TABLE piste ALTER COLUMN geometry_source SET DEFAULT 'not_available';
UPDATE piste SET geometry_source='not_available'
WHERE geom IS NULL AND geometry_source='synthetic';
CREATE INDEX IF NOT EXISTS piste_geom_gix ON piste USING GIST(geom);
CREATE TABLE IF NOT EXISTS forecast_run(id bigserial PRIMARY KEY,created_at timestamptz NOT NULL DEFAULT now(),provider text NOT NULL,model_version text NOT NULL,mode text NOT NULL);
CREATE TABLE IF NOT EXISTS piste_prediction(id bigserial PRIMARY KEY,run_id bigint REFERENCES forecast_run(id),piste_id text REFERENCES piste(id),valid_at timestamptz NOT NULL,horizon_hours integer NOT NULL CHECK(horizon_hours IN (24,48,72,168,336)),swe_p10 real,swe_p50 real,swe_p90 real,continuity_probability real,ros_risk_index real,operational_status text NOT NULL DEFAULT 'unknown');
INSERT INTO resort(id,name) VALUES('formigal','Formigal'),('panticosa','Panticosa') ON CONFLICT DO NOTHING;


-- Append-only landing table for future normalized observations.
-- Aramon is read live; the API does not yet persist normalized observations. Infonieve backfill is pending.
CREATE TABLE IF NOT EXISTS normalized_observation (
    id bigserial PRIMARY KEY,
    source_family text NOT NULL CHECK (source_family IN ('aramon','infonieve','aemet','saih','open_meteo','manual')),
    source_id text NOT NULL,
    source_record_id text NOT NULL,
    resort_id text NOT NULL REFERENCES resort(id),
    variable text NOT NULL CHECK (variable IN (
        'snow_depth','snow_water_equivalent','air_temperature','precipitation',
        'rain','snowfall','wind_speed','piste_open_status','lift_open_status'
    )),
    value jsonb NOT NULL,
    unit text NOT NULL,
    observed_at timestamptz NOT NULL,
    valid_at timestamptz,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    quality_flag text NOT NULL DEFAULT 'unchecked'
        CHECK (quality_flag IN ('unchecked','accepted','suspect','rejected')),
    license_or_terms text NOT NULL,
    payload_sha256 char(64) NOT NULL CHECK (payload_sha256 ~ '^[0-9A-Fa-f]{64}$'),
    UNIQUE (source_family, source_id, source_record_id)
);
CREATE INDEX IF NOT EXISTS normalized_observation_resort_time_idx
    ON normalized_observation (resort_id, observed_at DESC);
CREATE INDEX IF NOT EXISTS normalized_observation_variable_time_idx
    ON normalized_observation (variable, observed_at DESC);
CREATE INDEX IF NOT EXISTS normalized_observation_quality_idx
    ON normalized_observation (quality_flag);


-- Immutable meteorological content identity, normalized hourly rows, and capture events.
CREATE TABLE IF NOT EXISTS weather_snapshot (
    snapshot_sha256 char(64) PRIMARY KEY CHECK (snapshot_sha256 ~ '^[0-9a-f]{64}$'),
    snapshot_id char(24) NOT NULL UNIQUE CHECK (snapshot_id ~ '^[0-9a-f]{24}$'),
    coordinates jsonb NOT NULL,
    hour_count integer NOT NULL CHECK (hour_count = 336),
    start_time timestamptz NOT NULL,
    end_time timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS weather_snapshot_hourly (
    snapshot_sha256 char(64) NOT NULL REFERENCES weather_snapshot(snapshot_sha256) ON DELETE RESTRICT,
    hour_index smallint NOT NULL CHECK (hour_index BETWEEN 0 AND 335),
    valid_at timestamptz NOT NULL,
    temperature_c double precision NOT NULL,
    precip_mm double precision NOT NULL,
    rain_mm double precision NOT NULL,
    snowfall_cm double precision NOT NULL,
    wind_kmh double precision NOT NULL,
    radiation_wm2 double precision NOT NULL,
    PRIMARY KEY (snapshot_sha256, hour_index),
    UNIQUE (snapshot_sha256, valid_at)
);
CREATE INDEX IF NOT EXISTS weather_snapshot_hourly_valid_at_idx
    ON weather_snapshot_hourly (valid_at);

CREATE TABLE IF NOT EXISTS weather_snapshot_capture (
    capture_id uuid PRIMARY KEY,
    snapshot_sha256 char(64) NOT NULL REFERENCES weather_snapshot(snapshot_sha256) ON DELETE RESTRICT,
    fetched_at timestamptz,
    snapshot_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    source text NOT NULL,
    data_type text NOT NULL,
    provenance_status text NOT NULL CHECK (provenance_status IN ('valid','degraded','unavailable')),
    stale boolean NOT NULL,
    synthetic boolean NOT NULL,
    served_from_cache boolean NOT NULL,
    fallback_reason text,
    source_payload jsonb,
    source_payload_bytes bytea,
    source_payload_sha256 char(64) CHECK (
        source_payload_sha256 IS NULL OR source_payload_sha256 ~ '^[0-9a-f]{64}$'
    ),
    CHECK (
        (synthetic = true AND source_payload IS NULL AND source_payload_bytes IS NULL
            AND source_payload_sha256 IS NULL)
        OR
        (synthetic = false AND source_payload IS NOT NULL AND source_payload_bytes IS NOT NULL
            AND source_payload_sha256 IS NOT NULL)
    )
);
CREATE INDEX IF NOT EXISTS weather_snapshot_capture_snapshot_idx
    ON weather_snapshot_capture (snapshot_sha256, ingested_at DESC);


-- Append-only ECMWF IFS/AIFS NWP forecast storage; not auto-applied in production.

