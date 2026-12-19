-- Version 0001: additive weather snapshot persistence tables.
-- This migration deliberately does not alter or seed the five pre-existing application tables.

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
