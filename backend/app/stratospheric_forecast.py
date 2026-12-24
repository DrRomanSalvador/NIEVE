"""ECMWF global 10 hPa stratospheric diagnostics.

This module deliberately produces global circulation indicators, not a local
Pyrenees snowfall forecast. The zonal-mean 60N/10hPa wind is a standard SSW
diagnostic variable; forecast easterlies are signals, not confirmed events.
Wave-1/2 amplitudes are retained as diagnostics, without uncalibrated thresholds.
"""
from __future__ import annotations

import asyncio
import hashlib
import math
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

SOURCE_ID = "ECMWF_STRATOSPHERE_10HPA"
SOURCE_URL = "https://www.ecmwf.int/en/forecasts/datasets/open-data"
LICENSE_STATUS = "CC_BY_4_0_COMMERCIAL_REUSE_WITH_ATTRIBUTION_TERMS_TEXT_EXTRACT_CAPTURED"
ATTRIBUTION = (
    "This service is based on data and products of the European Centre for "
    "Medium-Range Weather Forecasts (ECMWF). Copyright © 2026 ECMWF. "
    "Source: www.ecmwf.int. CC BY 4.0: https://creativecommons.org/licenses/by/4.0/. "
    "Modified by NivoFusion-Pyrenees."
)
LEVEL_HPA = 10
TARGET_LATITUDE = 60.0
STEPS_HOURS = tuple(range(0, 361, 24))
PARAMETERS = ("u", "t", "z")
MAX_GRIB_BYTES = 256 * 1024 * 1024
MAX_RUN_AGE_HOURS = 15.0
GRAVITY = 9.80665


def _utc(value) -> datetime:
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        raise ValueError("stratosphere_timestamp_invalid")
    if result.tzinfo is None:
        raise ValueError("stratosphere_timestamp_timezone_missing")
    return result.astimezone(timezone.utc)


def zonal_row_diagnostics(latitudes, longitudes, values, *, target_lat=TARGET_LATITUDE):
    """Return full-zonal row statistics; reject partial or duplicate longitude coverage."""
    if not (len(latitudes) == len(longitudes) == len(values)) or len(values) == 0:
        raise ValueError("stratosphere_grid_arrays_inconsistent")
    valid_lats = [float(x) for x in latitudes if math.isfinite(float(x))]
    if not valid_lats:
        raise ValueError("stratosphere_grid_latitudes_missing")
    nearest_lat = min(valid_lats, key=lambda x: abs(x - target_lat))
    if abs(nearest_lat - target_lat) > 0.13:
        raise ValueError("stratosphere_target_latitude_not_resolved")
    row = []
    for lat, lon, value in zip(latitudes, longitudes, values):
        lat, lon, value = float(lat), float(lon), float(value)
        if abs(lat - nearest_lat) > 1e-6:
            continue
        if not all(math.isfinite(x) for x in (lat, lon, value)):
            raise ValueError("stratosphere_grid_contains_non_finite")
        row.append((lon % 360.0, value))
    # A full 0.25-degree global latitude circle should contain ~1440 unique points.
    by_lon = {}
    for lon, value in row:
        key = round(lon, 6)
        if key in by_lon:
            raise ValueError("stratosphere_duplicate_longitude")
        by_lon[key] = value
    ordered = sorted(by_lon.items())
    if len(ordered) < 300 or ordered[-1][0] - ordered[0][0] < 359.0:
        raise ValueError("stratosphere_global_zonal_coverage_incomplete")
    lons = [item[0] for item in ordered]
    vals = [item[1] for item in ordered]
    n = len(vals)
    mean = sum(vals) / n
    waves = {}
    for wave in (1, 2):
        real = sum(v * math.cos(math.radians(wave * lon)) for lon, v in ordered)
        imag = sum(v * math.sin(math.radians(wave * lon)) for lon, v in ordered)
        waves[wave] = 2.0 * math.hypot(real, imag) / n
    return {
        "latitude_deg": nearest_lat,
        "zonal_mean": mean,
        "wave1_amplitude": waves[1],
        "wave2_amplitude": waves[2],
        "n_grid_points": n,
        "longitude_coverage_deg": lons[-1] - lons[0],
    }


def decode_global_grib(path: str | Path, *, run_issued_at: datetime):
    try:
        import eccodes
    except ImportError as exc:
        raise RuntimeError("eccodes_dependency_unavailable") from exc
    rows = []
    with Path(path).open("rb") as source:
        while True:
            handle = eccodes.codes_grib_new_from_file(source)
            if handle is None:
                break
            try:
                parameter = str(eccodes.codes_get(handle, "shortName"))
                level_type = str(eccodes.codes_get(handle, "typeOfLevel"))
                level = int(eccodes.codes_get(handle, "level"))
                if parameter not in PARAMETERS or level_type not in {"isobaricInhPa", "isobaricInPa"}:
                    continue
                if level != LEVEL_HPA:
                    continue
                end_step = int(eccodes.codes_get(handle, "endStep"))
                start_step = int(eccodes.codes_get(handle, "startStep"))
                latitudes, longitudes, values = eccodes.codes_grib_get_data(handle)
                diagnostics = zonal_row_diagnostics(latitudes, longitudes, values)
                units = str(eccodes.codes_get(handle, "units"))
                if parameter == "u":
                    value, diagnostic = diagnostics["zonal_mean"], "ZONAL_MEAN_U_WIND_60N_10HPA"
                    if units not in {"m s**-1", "m s-1"}:
                        raise ValueError("stratosphere_u_units_unexpected")
                elif parameter == "t":
                    value, diagnostic = diagnostics["zonal_mean"], "ZONAL_MEAN_TEMPERATURE_60N_10HPA"
                    if units != "K":
                        raise ValueError("stratosphere_temperature_units_unexpected")
                else:
                    if units in {"m**2 s**-2", "m^2 s^-2"}:
                        factor = 1.0 / GRAVITY
                    elif units in {"gpm", "m"}:
                        factor = 1.0
                    else:
                        raise ValueError("stratosphere_geopotential_units_unexpected")
                    value = diagnostics["wave1_amplitude"] * factor
                    diagnostic = "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"
                    rows.append({
                        "parameter": "z_wave2", "lead_hours": end_step,
                        "valid_at_utc": (_utc(run_issued_at) + timedelta(hours=end_step)).isoformat(),
                        "value": diagnostics["wave2_amplitude"] * factor,
                        "units": "m", "diagnostic": "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
                        "latitude_deg": diagnostics["latitude_deg"],
                        "n_grid_points": diagnostics["n_grid_points"],
                        "longitude_coverage_deg": diagnostics["longitude_coverage_deg"],
                    })
                rows.append({
                    "parameter": parameter, "lead_hours": end_step,
                    "valid_at_utc": (_utc(run_issued_at) + timedelta(hours=end_step)).isoformat(),
                    "value": value, "units": units if parameter != "z" else "m",
                    "diagnostic": diagnostic, "latitude_deg": diagnostics["latitude_deg"],
                    "n_grid_points": diagnostics["n_grid_points"],
                    "longitude_coverage_deg": diagnostics["longitude_coverage_deg"],
                })
            finally:
                eccodes.codes_release(handle)
    if not rows:
        raise ValueError("stratosphere_grib_contains_no_10hpa_global_fields")
    return rows


def validate_bundle(bundle: dict) -> dict:
    if bundle.get("status") != "AVAILABLE" or bundle.get("persistable") is not True:
        raise ValueError("stratosphere_bundle_not_persistable")
    required = (
        "source_id", "model_id", "stream", "product_type", "run_issued_at_utc",
        "retrieved_at_utc", "source_url", "transport_mirror", "raw_sha256",
        "raw_bytes", "license_status", "attribution", "spatial_support", "values",
    )
    for key in required:
        if bundle.get(key) in (None, "", []):
            raise ValueError(f"stratosphere_bundle_missing_{key}")
    if bundle["source_id"] != SOURCE_ID or bundle["model_id"] != "ifs":
        raise ValueError("stratosphere_source_or_model_invalid")
    if bundle["stream"] != "oper" or bundle["product_type"] != "fc":
        raise ValueError("stratosphere_product_invalid")
    if bundle.get("level_hpa") != LEVEL_HPA:
        raise ValueError("stratosphere_level_invalid")
    if bundle.get("spatial_support") != "GLOBAL_ZONAL_CIRCLE_60N_10HPA":
        raise ValueError("stratosphere_spatial_support_invalid")
    cycle = _utc(bundle["run_issued_at_utc"])
    _utc(bundle["retrieved_at_utc"])
    digest = str(bundle["raw_sha256"])
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest.lower()) or int(bundle["raw_bytes"]) <= 0:
        raise ValueError("stratosphere_raw_integrity_metadata_invalid")
    if bundle["transport_mirror"] not in {"google", "aws", "azure", "ecmwf"}:
        raise ValueError("stratosphere_transport_mirror_invalid")
    values = bundle["values"]
    keys = {(int(x["lead_hours"]), str(x["parameter"])) for x in values}
    expected = {(step, param) for step in STEPS_HOURS for param in ("u", "t", "z", "z_wave2")}
    if len(values) != len(expected) or keys != expected:
        raise ValueError("stratosphere_forecast_fields_incomplete")
    expected_units = {"u": {"m s**-1", "m s-1"}, "t": {"K"}, "z": {"m"}, "z_wave2": {"m"}}
    for item in values:
        lead = int(item["lead_hours"])
        parameter = str(item["parameter"])
        valid_at = _utc(item["valid_at_utc"])
        if valid_at != cycle + timedelta(hours=lead):
            raise ValueError("stratosphere_valid_time_mismatch")
        if item["latitude_deg"] != TARGET_LATITUDE or int(item["n_grid_points"]) < 300:
            raise ValueError("stratosphere_global_support_invalid")
        if float(item["longitude_coverage_deg"]) < 359.0:
            raise ValueError("stratosphere_global_longitude_coverage_invalid")
        value = float(item["value"])
        if not math.isfinite(value) or item["units"] not in expected_units[parameter]:
            raise ValueError("stratosphere_value_or_units_invalid")
    return bundle

def _default_client_factory(mirror: str):
    from ecmwf.opendata import Client
    return Client(source=mirror, model="ifs", resol="0p25")


async def fetch_stratospheric_forecast(*, client_factory: Callable | None = None,
                                       decoder: Callable = decode_global_grib,
                                       now: datetime | None = None,
                                       transport_mirror: str = "google") -> dict:
    if transport_mirror not in {"google", "aws", "azure", "ecmwf"}:
        raise ValueError("stratosphere_transport_mirror_invalid")
    client = (client_factory or _default_client_factory)(transport_mirror)
    latest_request = {
        "stream": "oper", "type": "fc", "levtype": "pl",
        "param": "u", "levelist": LEVEL_HPA, "step": 24,
    }
    cycle = _utc(await asyncio.to_thread(client.latest, **latest_request))
    current = _utc(now or datetime.now(timezone.utc))
    age = (current - cycle).total_seconds() / 3600
    if age < 0 or age > MAX_RUN_AGE_HOURS or cycle.hour not in {0, 6, 12, 18}:
        return {"status": "UNAVAILABLE", "persistable": False, "error_code": "STRATOSPHERE_CYCLE_STALE_OR_INVALID"}
    request = {
        "stream": "oper", "type": "fc", "levtype": "pl",
        "param": list(PARAMETERS), "levelist": [LEVEL_HPA],
        "step": list(STEPS_HOURS),
    }
    with tempfile.TemporaryDirectory(prefix="nieve-stratosphere-") as directory:
        target = Path(directory) / "stratosphere.grib2"
        await asyncio.to_thread(client.retrieve, **request, target=str(target))
        if not target.is_file():
            raise ValueError("stratosphere_grib_download_missing")
        size = target.stat().st_size
        if size <= 0 or size > MAX_GRIB_BYTES:
            raise ValueError("stratosphere_grib_size_out_of_bounds")
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        values = await asyncio.to_thread(decoder, target, run_issued_at=cycle)
    bundle = {
        "status": "AVAILABLE", "persistable": True, "source_id": SOURCE_ID,
        "model_id": "ifs", "model_family": "IFS", "stream": "oper", "product_type": "fc",
        "run_issued_at_utc": cycle.isoformat(), "retrieved_at_utc": current.isoformat(),
        "source_url": SOURCE_URL, "transport_mirror": transport_mirror,
        "raw_sha256": digest, "raw_bytes": size, "license_status": LICENSE_STATUS,
        "attribution": ATTRIBUTION, "spatial_support": "GLOBAL_ZONAL_CIRCLE_60N_10HPA",
        "level_hpa": LEVEL_HPA, "values": values,
    }
    return validate_bundle(bundle)


def persist_bundle(bundle: dict) -> dict:
    """Insert immutable run/diagnostic rows and verify exact stored content."""
    import psycopg
    dsn = os.getenv("DATABASE_URL", "").strip()
    if dsn.startswith("postgres://"):
        dsn = "postgresql://" + dsn[len("postgres://"):]
    if not dsn:
        return {"persisted": False, "status": "DATABASE_URL_MISSING"}
    validate_bundle(bundle)
    try:
        with psycopg.connect(dsn, connect_timeout=3) as conn:
            run_values = (
                bundle["source_id"], bundle["model_id"], bundle["stream"], bundle["product_type"],
                _utc(bundle["run_issued_at_utc"]), _utc(bundle["retrieved_at_utc"]),
                bundle["source_url"], bundle["transport_mirror"], bundle["raw_sha256"],
                int(bundle["raw_bytes"]), bundle["license_status"], bundle["attribution"],
                bundle["spatial_support"],
            )
            run = conn.execute(
                """INSERT INTO stratospheric_forecast_run
                   (source_id,model_id,stream,product_type,run_issued_at,retrieved_at,
                    source_url,transport_mirror,raw_sha256,raw_bytes,license_status,
                    attribution,spatial_support)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (source_id,model_id,stream,product_type,run_issued_at,raw_sha256)
                   DO NOTHING RETURNING id""",
                run_values,
            ).fetchone()
            if run is None:
                run = conn.execute(
                    """SELECT id,source_id,model_id,stream,product_type,run_issued_at,retrieved_at,
                              source_url,transport_mirror,raw_sha256,raw_bytes,license_status,
                              attribution,spatial_support
                       FROM stratospheric_forecast_run
                       WHERE source_id=%s AND model_id=%s AND stream=%s AND product_type=%s
                         AND run_issued_at=%s AND raw_sha256=%s""",
                    (bundle["source_id"],bundle["model_id"],bundle["stream"],bundle["product_type"],
                     _utc(bundle["run_issued_at_utc"]),bundle["raw_sha256"]),
                ).fetchone()
                if run is None or tuple(run[1:]) != run_values:
                    raise RuntimeError("stratosphere_run_immutable_metadata_mismatch")
            else:
                run = (run[0], *run_values)
            run_id = int(run[0])
            expected_rows = sorted(
                [(run_id, int(v["lead_hours"]), _utc(v["valid_at_utc"]), str(v["parameter"]),
                  10, 60.0, float(v["value"]), str(v["units"]), str(v["diagnostic"]),
                  int(v["n_grid_points"]), float(v["longitude_coverage_deg"])) for v in bundle["values"]],
                key=lambda row: (row[1], row[3]),
            )
            with conn.cursor() as cursor:
                cursor.executemany(
                    """INSERT INTO stratospheric_forecast_value
                       (run_id,lead_hours,valid_at,parameter,level_hpa,latitude_deg,value,units,
                        diagnostic,n_grid_points,longitude_coverage_deg)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (run_id,lead_hours,parameter) DO NOTHING""",
                    expected_rows,
                )
            stored_rows = conn.execute(
                """SELECT run_id,lead_hours,valid_at,parameter,level_hpa,latitude_deg,value,units,
                          diagnostic,n_grid_points,longitude_coverage_deg
                   FROM stratospheric_forecast_value WHERE run_id=%s
                   ORDER BY lead_hours,parameter""",
                (run_id,),
            ).fetchall()
            if len(stored_rows) != len(expected_rows) or any(
                tuple(stored) != expected
                for stored, expected in zip(stored_rows, expected_rows)
            ):
                raise RuntimeError("stratosphere_value_immutable_content_mismatch")
        return {"persisted": True, "status": "PERSISTED", "run_id": run_id,
                "values": len(expected_rows), "raw_archived": False}
    except Exception as exc:
        return {"persisted": False, "status": "PERSISTENCE_FAILED",
                "error_type": type(exc).__name__}

def classify_wind_reversal(wind_ms: float) -> str:
    """Forecast-only diagnostic; it is not an observed major SSW declaration."""
    value = float(wind_ms)
    if not math.isfinite(value):
        raise ValueError("stratosphere_wind_not_finite")
    return "FORECAST_EASTERLY_WIND_REVERSAL_SIGNAL" if value < 0 else "FORECAST_WESTERLY_WIND"
