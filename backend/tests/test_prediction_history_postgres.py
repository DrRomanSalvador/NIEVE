import asyncio
import hashlib
from dataclasses import replace
import os
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from psycopg.types.json import Jsonb

from app import db
from app.catalog import PISTES
from app.engine import HORIZONS


DATABASE_URL = os.getenv("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="isolated PostGIS DATABASE_URL required")


def test_prediction_history_persists_provider_and_exact_weather_snapshot():
    piste = next(item for item in PISTES if item.resort == "formigal")
    now = datetime.now(timezone.utc)
    digest = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
    snapshot_id = digest[:24]
    capture_id = uuid.uuid4()

    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(
            """INSERT INTO weather_snapshot
               (snapshot_sha256, snapshot_id, coordinates, hour_count, start_time, end_time)
               VALUES (%s, %s, %s, 336, %s, %s)""",
            (digest, snapshot_id, Jsonb({"latitude": 42.77, "longitude": -0.36}),
             now, now + timedelta(hours=335)),
        )
        connection.execute(
            """INSERT INTO weather_snapshot_capture
               (capture_id, snapshot_sha256, fetched_at, snapshot_at, source, data_type,
                provenance_status, stale, synthetic, served_from_cache)
               VALUES (%s, %s, %s, %s, %s, 'forecast', 'degraded', false, true, false)""",
            (capture_id, digest, now, now, "ci_test_provider"),
        )
        connection.execute(
            """INSERT INTO piste
               (id, resort_id, sector, official_name, difficulty)
               VALUES (%s, 'formigal', %s, %s, 'blue')
               ON CONFLICT (id) DO NOTHING""",
            (piste.id, piste.sector, piste.name),
        )

    if db._CONNECTION is not None:
        asyncio.run(db._close_connection())
    db._DATABASE_URL = DATABASE_URL
    db._PERSISTENCE_AUTO_INIT = False
    db._SCHEMA_READY = False
    db._CONNECTION = None
    db._RETRY_AFTER = 0.0
    db._READINESS_CACHE.clear()
    result = {
        "initial_swe_status": "derived_from_piste_specific_depth_range",
        "initial_snow_observation": {
            "spatial_scope": "individual_piste",
            "piste_id": piste.id,
            "source": "ci_test_station",
            "source_record_id": "ci-observation-001",
            "observed_at": now.isoformat(),
        },
        "horizons": {
            name: {
                "swe_mm": {"p10": 10.0, "p50": 20.0, "p90": 30.0},
                "physical_continuity_probability": 0.8,
                "ros_risk_probability": 0.1,
            }
            for name in HORIZONS
        }
    }
    try:
        persisted = asyncio.run(db.persist_predictions(
            [(piste, result)],
            "public",
            [],
            weather_snapshot_sha256=digest,
            provider="ci_test_provider",
        ))
        assert persisted is True

        history = asyncio.run(db.load_prediction_history("formigal", limit=100))
        assert history["status"] == "OK"
        matches = [
            item for item in history["items"]
            if item["weather_snapshot"] and item["weather_snapshot"]["sha256"] == digest
        ]
        assert len(matches) == len(HORIZONS)
        assert {item["provider"] for item in matches} == {"ci_test_provider"}
        assert {item["weather_snapshot"]["snapshot_id"] for item in matches} == {snapshot_id}
        assert {item["weather_snapshot"]["source"] for item in matches} == {"ci_test_provider"}

        invalid_piste = replace(piste, id="ci-history-missing-piste")
        rejected = asyncio.run(db.persist_predictions(
            [(invalid_piste, result)],
            "public",
            [],
            weather_snapshot_sha256=digest,
            provider="ci_test_provider",
        ))
        assert rejected is False
        with psycopg.connect(DATABASE_URL) as connection:
            provenance_rows = connection.execute(
                "SELECT COUNT(*) FROM forecast_run_provenance WHERE weather_snapshot_sha256 = %s",
                (digest,),
            ).fetchone()[0]
        assert provenance_rows == 1

        panticosa = asyncio.run(db.load_prediction_history("panticosa", limit=100))
        assert panticosa["status"] == "OK"
        assert all(item["resort"] == "panticosa" for item in panticosa["items"])
        assert not any(
            item["weather_snapshot"] and item["weather_snapshot"]["sha256"] == digest
            for item in panticosa["items"]
        )
    finally:
        if db._CONNECTION is not None:
            asyncio.run(db._close_connection())
