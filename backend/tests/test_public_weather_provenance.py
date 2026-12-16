import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from app.db import validate_weather_snapshot


def test_public_open_meteo_snapshot_is_valid_external_provenance():
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows = [
        {
            "time": (now + timedelta(hours=index)).isoformat(),
            "temperature_c": -2.0,
            "precip_mm": 0.1,
            "rain_mm": 0.0,
            "snowfall_cm": 0.2,
            "wind_kmh": 12.0,
            "radiation_wm2": 40.0,
        }
        for index in range(336)
    ]
    coordinates = {"latitude": 42.77, "longitude": -0.36}
    canonical = json.dumps(
        {"coordinates": coordinates, "hourly": rows},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    timestamp = now.isoformat()
    bundle = {
        "data": rows,
        "raw_payload_bytes": b"{}",
        "metadata": {
            "source": "open_meteo_public",
            "synthetic": False,
            "stale": False,
            "provenance_status": "valid",
            "coordinates": coordinates,
            "snapshot_id": digest[:24],
            "snapshot_sha256": digest,
            "capture_id": str(uuid.uuid4()),
            "snapshot_at": timestamp,
            "fetched_at": timestamp,
        },
    }

    validated = validate_weather_snapshot(bundle)
    assert validated["metadata"]["source"] == "open_meteo_public"
    assert validated["metadata"]["provenance_status"] == "valid"
