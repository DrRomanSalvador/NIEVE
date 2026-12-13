CREATE EXTENSION IF NOT EXISTS postgis;
CREATE TABLE IF NOT EXISTS resort(id text PRIMARY KEY,name text NOT NULL CHECK(id IN ('formigal','panticosa')));
CREATE TABLE IF NOT EXISTS piste(id text PRIMARY KEY,resort_id text NOT NULL REFERENCES resort(id),sector text NOT NULL,official_name text NOT NULL,difficulty text,upper_m integer,lower_m integer,length_m integer,geometry_source text NOT NULL DEFAULT 'synthetic',geom geometry(LineString,4326));
CREATE INDEX IF NOT EXISTS piste_geom_gix ON piste USING GIST(geom);
CREATE TABLE IF NOT EXISTS forecast_run(id bigserial PRIMARY KEY,created_at timestamptz NOT NULL DEFAULT now(),provider text NOT NULL,model_version text NOT NULL,mode text NOT NULL);
CREATE TABLE IF NOT EXISTS piste_prediction(id bigserial PRIMARY KEY,run_id bigint REFERENCES forecast_run(id),piste_id text REFERENCES piste(id),valid_at timestamptz NOT NULL,horizon_hours integer NOT NULL CHECK(horizon_hours IN (24,48,72,168,336)),swe_p10 real,swe_p50 real,swe_p90 real,continuity_probability real,ros_risk_index real,operational_status text NOT NULL DEFAULT 'unknown');
INSERT INTO resort(id,name) VALUES('formigal','Formigal'),('panticosa','Panticosa') ON CONFLICT DO NOTHING;


-- Normalized ingestion landing zone. No provider is connected by this schema alone.
CREATE TABLE IF NOT EXISTS data_source (
    id text PRIMARY KEY,
    family text NOT NULL CHECK (family IN ('aramon','aemet','saih','open_meteo','manual')),
    display_name text NOT NULL,
    endpoint text,
    terms_reference text,
    enabled boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS source_observation (
    id bigserial PRIMARY KEY,
    source_id text NOT NULL REFERENCES data_source(id),
    source_record_id text NOT NULL,
    resort_id text NOT NULL REFERENCES resort(id),
    variable text NOT NULL CHECK (variable IN (
        'snow_depth','snow_water_equivalent','air_temperature',
        'precipitation','rain','snowfall','wind_speed',
        'piste_open_status','lift_open_status'
    )),
    value_numeric double precision,
    value_text text,
    unit text NOT NULL,
    observed_at timestamptz NOT NULL,
    valid_at timestamptz,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    quality_flag text NOT NULL DEFAULT 'unchecked'
        CHECK (quality_flag IN ('unchecked','accepted','suspect','rejected')),
    license_or_terms text NOT NULL,
    payload_sha256 char(64) NOT NULL,
    UNIQUE (source_id, source_record_id),
    CHECK ((value_numeric IS NOT NULL)::int + (value_text IS NOT NULL)::int = 1),
    CHECK (value_numeric IS NULL OR value_numeric > '-Infinity'::float8 AND value_numeric < 'Infinity'::float8)
);
CREATE INDEX IF NOT EXISTS source_observation_resort_time_idx
    ON source_observation (resort_id, variable, observed_at DESC);
CREATE INDEX IF NOT EXISTS source_observation_quality_idx
    ON source_observation (quality_flag, observed_at DESC);

-- Registry entries are disabled until access, terms and field mappings are reviewed.
INSERT INTO data_source (id, family, display_name, endpoint, terms_reference, enabled)
VALUES
    ('aramon-public', 'aramon', 'Aramón public information', NULL, 'Review operator terms before ingestion', false),
    ('aemet', 'aemet', 'AEMET', NULL, 'Review API terms and attribution', false),
    ('saih', 'saih', 'SAIH', NULL, 'Review basin/operator terms and station metadata', false),
    ('open-meteo', 'open_meteo', 'Open-Meteo', 'https://api.open-meteo.com/v1/forecast', 'https://open-meteo.com/en/terms', false)
ON CONFLICT (id) DO NOTHING;


-- Append-only landing table for future normalized observations.
-- No provider is connected to this table in v0.5.0.
CREATE TABLE IF NOT EXISTS normalized_observation (
    id bigserial PRIMARY KEY,
    source_family text NOT NULL CHECK (source_family IN ('aramon','aemet','saih','open_meteo','manual')),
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
