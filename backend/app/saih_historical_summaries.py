"""Historical SAIH telenivometer summaries; explicitly not raw time series."""
from __future__ import annotations
import json
from pathlib import Path

_DATA = Path(__file__).resolve().parents[2] / "data" / "saih_telenivometer_historical_summaries_2025_2026.json"


def load_saih_telenivometer_historical_summaries() -> dict:
    try:
        payload = json.loads(_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("saih_historical_summaries_unavailable_or_invalid") from exc
    if payload.get("source_id") != "SAIH_EBRO_TELENIVOMETER_HISTORICAL_SUMMARIES":
        raise RuntimeError("saih_historical_summaries_source_identity_invalid")
    if payload.get("source_capture", {}).get("live_access_verified_by_ci") is not False:
        raise RuntimeError("saih_historical_summary_live_status_must_remain_explicit")
    stations = payload.get("stations")
    if not isinstance(stations, list) or {item.get("station_id") for item in stations} != {"N003", "N004"}:
        raise RuntimeError("saih_historical_summary_station_inventory_invalid")
    for station in stations:
        coords = station.get("coordinates_source", {})
        if coords.get("datum_or_epsg") != "ETRS89 / UTM zone 30N (EPSG:25830)":
            raise RuntimeError("saih_historical_summary_crs_not_cross_checked")
        for period in station.get("periods", []):
            if "SUMMARY_ONLY_NO_RAW_TIME_SERIES" not in period.get("quality_flags", []):
                raise RuntimeError("saih_historical_summary_raw_series_flag_missing")
    return payload


def saih_telenivometer_historical_summary() -> dict:
    return load_saih_telenivometer_historical_summaries()
