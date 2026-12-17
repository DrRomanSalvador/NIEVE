#!/usr/bin/env python3
"""Fail-closed structural validation for the complete PostGIS schema."""
import os
import psycopg

required_tables = {
    "resort", "piste", "forecast_run", "piste_prediction",
    "normalized_observation", "weather_snapshot", "weather_snapshot_hourly",
    "weather_snapshot_capture", "nwp_forecast_run", "nwp_forecast_value",
}
required_indexes = {
    "piste_geom_gix", "normalized_observation_resort_time_idx",
    "normalized_observation_variable_time_idx", "normalized_observation_quality_idx",
    "weather_snapshot_hourly_valid_at_idx", "weather_snapshot_capture_snapshot_idx",
    "nwp_forecast_run_cycle_idx", "nwp_forecast_value_valid_idx",
    "nwp_forecast_value_run_idx",
}
with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    tables = {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
    indexes = {r[0] for r in conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname='public'")}
    missing_tables = sorted(required_tables - tables)
    missing_indexes = sorted(required_indexes - indexes)
    geometry = conn.execute("""
        SELECT postgis_typmod_type(a.atttypmod), postgis_typmod_srid(a.atttypmod)
        FROM pg_attribute a
        JOIN pg_class c ON c.oid=a.attrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relname='piste' AND a.attname='geom'
    """).fetchone()
    prediction_constraints = {r[0] for r in conn.execute("""
        SELECT conname FROM pg_constraint
        WHERE conrelid='public.piste_prediction'::regclass
    """)}
    observation_constraints = {r[0] for r in conn.execute("""
        SELECT conname FROM pg_constraint
        WHERE conrelid='public.normalized_observation'::regclass
    """)}
    nwp_run_constraints = {r[0] for r in conn.execute("""
        SELECT conname FROM pg_constraint
        WHERE conrelid='public.nwp_forecast_run'::regclass
    """)}
    nwp_value_constraints = {r[0] for r in conn.execute("""
        SELECT conname FROM pg_constraint
        WHERE conrelid='public.nwp_forecast_value'::regclass
    """)}
    errors = []
    if missing_tables: errors.append(f"missing tables: {missing_tables}")
    if missing_indexes: errors.append(f"missing indexes: {missing_indexes}")
    if geometry != ("LineString", 4326): errors.append(f"piste.geom expected LineString/4326, got {geometry}")
    if not any("horizon_hours" in x for x in prediction_constraints): errors.append("piste_prediction horizon constraint missing")
    if not any("source_family" in x for x in observation_constraints): errors.append("normalized_observation source_family constraint missing")
    if not any("raw_sha256" in x for x in nwp_run_constraints): errors.append("nwp_forecast_run raw_sha256 constraint missing")
    if not any("grid_distance_km" in x for x in nwp_value_constraints): errors.append("nwp_forecast_value spatial support constraint missing")
    if errors:
        raise SystemExit("SCHEMA_VALIDATION_FAILED: " + "; ".join(errors))
    print({"status":"SCHEMA_VALIDATED", "tables":sorted(required_tables), "indexes":sorted(required_indexes), "piste_geom":geometry, "prediction_constraints":sorted(prediction_constraints), "observation_constraints":sorted(observation_constraints), "nwp_run_constraints":sorted(nwp_run_constraints), "nwp_value_constraints":sorted(nwp_value_constraints)})
