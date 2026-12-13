CREATE EXTENSION IF NOT EXISTS postgis;
CREATE TABLE IF NOT EXISTS resort(id text PRIMARY KEY,name text NOT NULL CHECK(id IN ('formigal','panticosa')));
CREATE TABLE IF NOT EXISTS piste(id text PRIMARY KEY,resort_id text NOT NULL REFERENCES resort(id),sector text NOT NULL,official_name text NOT NULL,difficulty text,upper_m integer,lower_m integer,length_m integer,geometry_source text NOT NULL DEFAULT 'synthetic',geom geometry(LineString,4326));
CREATE INDEX IF NOT EXISTS piste_geom_gix ON piste USING GIST(geom);
CREATE TABLE IF NOT EXISTS forecast_run(id bigserial PRIMARY KEY,created_at timestamptz NOT NULL DEFAULT now(),provider text NOT NULL,model_version text NOT NULL,mode text NOT NULL);
CREATE TABLE IF NOT EXISTS piste_prediction(id bigserial PRIMARY KEY,run_id bigint REFERENCES forecast_run(id),piste_id text REFERENCES piste(id),valid_at timestamptz NOT NULL,horizon_hours integer NOT NULL CHECK(horizon_hours IN (24,48,72,168,336)),swe_p10 real,swe_p50 real,swe_p90 real,continuity_probability real,ros_risk_index real,operational_status text NOT NULL DEFAULT 'unknown');
INSERT INTO resort(id,name) VALUES('formigal','Formigal'),('panticosa','Panticosa') ON CONFLICT DO NOTHING;
