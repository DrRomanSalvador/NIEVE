"""Public SAIH Ebro snow-station inventory with unaltered source coordinates."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_DEFAULT_DATASET = Path(__file__).resolve().parents[2] / "data" / "saih_telenivometer_stations.json"
DATASET_PATH = Path(os.getenv("SAIH_SNOW_STATIONS_PATH", str(_DEFAULT_DATASET)))"


def load_saih_snow_stations() -> dict[str, Any]:
    try:
        payload = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("saih_station_inventory_unavailable_or_invalid") from exc
    if payload.get("schema_version") != "1.0" or payload.get("source_id") != "SAIH_EBRO_TELENIVOMETER_NETWORK":
        raise RuntimeError("saih_station_inventory_identity_invalid")
    stations = payload.get("stations")
    if not isinstance(stations, list) or not stations:
        raise RuntimeError("saih_station_inventory_missing")
    seen: set[str] = set()
    for station in stations:
        station_id = station.get("station_id")
        if not station_id or station_id in seen:
            raise RuntimeError("saih_station_id_missing_or_duplicate")
        seen.add(station_id)
        for key in ("x", "y", "z_m"):
            if not isinstance(station.get(key), (int, float)):
                raise RuntimeError("saih_station_coordinate_invalid")
        if station.get("status") != "PUBLIC_STATION_PAGE":
            raise RuntimeError("saih_station_status_invalid")
    return payload


def saih_snow_station_summary(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_id": payload["source_id"],
        "source_owner": payload["source_owner"],
        "coordinate_reference": payload["coordinate_reference"],
        "stations": payload["stations"],
        "notice": "Coordinates are reproduced as published in UTM zone 30; the station pages do not specify a datum/EPSG code. No WGS84 conversion or piste association is asserted.",
    }
