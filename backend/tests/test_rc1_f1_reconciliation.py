"""RC1 F1 reconciliation against the isolated Docker Compose PostGIS database.

The fixture is synthetic, runs inside one transaction, and is rolled back.
It distinguishes in-memory alert projections from persisted prediction and
weather-capture rows. It never targets Railway or production.
"""
import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import psycopg
import pytest

from app.main import ALERT_HORIZONS, _build_alert_contract

pytestmark = pytest.mark.integration


def _result():
    values = {
        "ros_risk_probability": 0.30,
        "ros_severe_member_fraction": 0.30,
        "ros_severe_member_count": 150,
        "ros_event_threshold_mm": {"p10": 5.0, "p50": 6.0, "p90": 7.0},
        "ros_severe_threshold_mm": {"p10": 20.0, "p50": 22.0, "p90": 24.0},
        "ros_rain_on_snow_mm": {"p10": 5.0, "p50": 8.0, "p90": 12.0},
        "ros_source_rain_on_snow_mm": {"p10": 2.0, "p50": 4.0, "p90": 6.0},
        "physical_continuity_probability": 0.35,
        "physical_depth_threshold_probability": 0.90,
        "physical_swe_threshold_probability": 0.92,
        "physical_ros_severe_exclusion_probability": 0.70,
        "physical_continuity_counts": {
            "depth_pass": 450,
            "swe_pass": 460,
            "ros_severe_excluded": 350,
            "joint_pass": 175,
            "ensemble_members": 500,
        },
    }
    return {"horizons": {horizon: dict(values) for horizon in ALERT_HORIZONS}}


def test_rc1_f1_compose_postgres_fixture_counts_alerts_pistes_and_capture_events():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        pytest.skip("Compose DATABASE_URL is required")

    now = datetime.now(timezone.utc)
    piste_rows = [
        ("rc1-f1-formigal-001", "formigal", "RC1 fixture", "Formigal fixture piste"),
        ("rc1-f1-panticosa-001", "panticosa", "RC1 fixture", "Panticosa fixture piste"),
    ]
    pistes = [
        SimpleNamespace(id=row[0], resort=row[1], sector=row[2], name=row[3])
        for row in piste_rows
    ]
    results = [_result() for _ in pistes]
    observations = {p.id: {"observed_at": now.isoformat()} for p in pistes}
    alert_items, evaluations = _build_alert_contract(
        pistes,
        results,
        {"provenance_status": "valid", "synthetic": False, "stale": False},
        {"stale": False, "freshness": "fresh"},
        observations,
    )

    digest = hashlib.sha256(b"nieve-rc1-f1-compose-fixture-v1").hexdigest()
    snapshot_id = digest[:24]
    capture_id = uuid.uuid4()

    conn = psycopg.connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO piste
                   (id, resort_id, sector, official_name, difficulty, upper_m, lower_m)
                   VALUES (%s, %s, %s, %s, 'blue', 2000, 1700)""",
                piste_rows,
            )
            cur.execute(
                """INSERT INTO forecast_run (provider, model_version, mode)
                   VALUES ('rc1_fixture', 'fixture', 'fixture') RETURNING id"""
            )
            run_id = cur.fetchone()[0]
            prediction_rows = [
                (run_id, piste.id, now + timedelta(hours=hours), hours,
                 10.0, 12.0, 14.0, 0.35, 0.30, "unknown")
                for piste in pistes
                for hours in (24, 48, 72, 168, 336)
            ]
            cur.executemany(
                """INSERT INTO piste_prediction
                   (run_id, piste_id, valid_at, horizon_hours, swe_p10, swe_p50,
                    swe_p90, continuity_probability, ros_risk_index, operational_status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                prediction_rows,
            )
            cur.execute(
                """INSERT INTO weather_snapshot
                   (snapshot_sha256, snapshot_id, coordinates, hour_count, start_time, end_time)
                   VALUES (%s, %s, %s::jsonb, 336, %s, %s)""",
                (digest, snapshot_id, json.dumps({"lat": 42.77, "lon": -0.36}),
                 now, now + timedelta(hours=336)),
            )
            cur.execute(
                """INSERT INTO weather_snapshot_capture
                   (capture_id, snapshot_sha256, fetched_at, snapshot_at, source,
                    data_type, provenance_status, stale, synthetic, served_from_cache,
                    fallback_reason)
                   VALUES (%s, %s, %s, %s, 'rc1_fixture', 'fixture',
                           'unavailable', true, true, false, 'deterministic CI fixture')""",
                (capture_id, digest, now, now),
            )

            ids = [p.id for p in pistes]
            cur.execute("SELECT count(*) FROM piste WHERE id = ANY(%s)", (ids,))
            persisted_pistes = cur.fetchone()[0]
            cur.execute(
                "SELECT count(*), count(DISTINCT piste_id) FROM piste_prediction WHERE run_id = %s",
                (run_id,),
            )
            prediction_count, prediction_piste_ids = cur.fetchone()
            cur.execute(
                "SELECT count(*) FROM weather_snapshot_capture WHERE capture_id = %s",
                (capture_id,),
            )
            capture_events = cur.fetchone()[0]
            cur.execute(
                "SELECT to_regclass('public.alert'), to_regclass('public.alert_event')"
            )
            alert_tables = cur.fetchone()
            cur.execute("SELECT count(*) FROM forecast_run WHERE id = %s", (run_id,))
            forecast_run_records = cur.fetchone()[0]

        assert len(alert_items) == 20
        assert len(evaluations) == 20
        assert len({item["piste_id"] for item in alert_items}) == 2
        assert persisted_pistes == 2
        assert (prediction_count, prediction_piste_ids) == (10, 2)
        assert capture_events == 1
        assert forecast_run_records == 1
        print(
            "RC1_F1_FIXTURE_COUNTS "
            f"alert_records_in_memory={len(alert_items)} "
            f"distinct_alert_piste_ids={len({item['piste_id'] for item in alert_items})} "
            f"evaluations={len(evaluations)} persisted_piste_rows={persisted_pistes} "
            f"prediction_rows={prediction_count} prediction_distinct_piste_ids={prediction_piste_ids} "
            f"forecast_run_records={forecast_run_records} weather_capture_events={capture_events} "
            f"persisted_alert_tables={alert_tables}"
        )
        assert alert_tables == (None, None)
    finally:
        conn.rollback()
        conn.close()
