CREATE TABLE resort (
    id text PRIMARY KEY,
    name text NOT NULL CHECK(id IN ('formigal','panticosa'))
);
CREATE TABLE piste (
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
CREATE INDEX piste_geom_gix ON piste USING GIST(geom);
CREATE TABLE forecast_run (
    id bigserial PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    provider text NOT NULL,
    model_version text NOT NULL,
    mode text NOT NULL
);
CREATE TABLE piste_prediction (
    id bigserial PRIMARY KEY,
    run_id bigint REFERENCES forecast_run(id),
    piste_id text REFERENCES piste(id),
    valid_at timestamptz NOT NULL,
    horizon_hours integer NOT NULL CHECK(horizon_hours IN (24,48,72,168,336)),
    swe_p10 real,
    swe_p50 real,
    swe_p90 real,
    continuity_probability real,
    ros_risk_index real,
    operational_status text NOT NULL DEFAULT 'unknown'
);
CREATE TABLE normalized_observation (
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
CREATE INDEX normalized_observation_resort_time_idx
    ON normalized_observation (resort_id, observed_at DESC);
CREATE INDEX normalized_observation_variable_time_idx
    ON normalized_observation (variable, observed_at DESC);
CREATE INDEX normalized_observation_quality_idx
    ON normalized_observation (quality_flag);
