"""NOAA GFS global 10 hPa stratospheric forecast diagnostics.

This module produces global circulation indicators, not a local Pyrenees
snowfall forecast. Forecast easterlies are signals, not confirmed SSW events.
Wave-1/2 amplitudes are retained without uncalibrated thresholds.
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

SOURCE_ID = "NOAA_GFS_STRATOSPHERE_10HPA"
SOURCE_URL = "https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25b"
FILTER_URL = "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25b.pl"
AWS_S3_BASE_URL = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
MAX_SELECTED_GRIB_MESSAGE_BYTES = 32 * 1024 * 1024
LICENSE_STATUS = "NOAA_PUBLIC_DATA_SOURCE_ATTRIBUTION_RECOMMENDED_PRODUCT_TERMS_REVIEW"
ATTRIBUTION = (
    "NOAA/NWS/NCEP Global Forecast System (GFS) data, retrieved via NOAA NOMADS. "
    "Source: https://nomads.ncep.noaa.gov/"
)
LEVEL_HPA = 10
TARGET_LATITUDE = 60.0
STEPS_HOURS = tuple(range(24, 361, 24))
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
        "latitude_deg": nearest_lat, "zonal_mean": mean,
        "wave1_amplitude": waves[1], "wave2_amplitude": waves[2],
        "n_grid_points": n, "longitude_coverage_deg": lons[-1] - lons[0],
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
                short_name = str(eccodes.codes_get(handle, "shortName")).lower()
                parameter = {"gh": "z", "z": "z", "u": "u", "t": "t"}.get(short_name)
                level_type = str(eccodes.codes_get(handle, "typeOfLevel"))
                level = int(eccodes.codes_get(handle, "level"))
                if parameter not in PARAMETERS or level_type not in {"isobaricInhPa", "isobaricInPa"}:
                    continue
                if level_type == "isobaricInPa":
                    level = int(round(level / 100.0))
                if level != LEVEL_HPA:
                    continue
                end_step = int(eccodes.codes_get(handle, "endStep"))
                latitudes, longitudes, values = eccodes.codes_grib_get_data(handle)
                diagnostics = zonal_row_diagnostics(latitudes, longitudes, values)
                units = str(eccodes.codes_get(handle, "units"))
                if parameter == "u":
                    value, unit, diagnostic = diagnostics["zonal_mean"], "m s**-1", "ZONAL_MEAN_U_WIND_60N_10HPA"
                    if units not in {"m s**-1", "m s-1"}:
                        raise ValueError("stratosphere_u_units_unexpected")
                elif parameter == "t":
                    value, unit, diagnostic = diagnostics["zonal_mean"], "K", "ZONAL_MEAN_TEMPERATURE_60N_10HPA"
                    if units != "K":
                        raise ValueError("stratosphere_temperature_units_unexpected")
                else:
                    if units in {"m**2 s**-2", "m^2 s^-2"}:
                        factor = 1.0 / GRAVITY
                    elif units in {"gpm", "m"}:
                        factor = 1.0
                    else:
                        raise ValueError("stratosphere_geopotential_units_unexpected")
                    value, unit, diagnostic = (
                        diagnostics["wave1_amplitude"] * factor, "m",
                        "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
                    )
                    rows.append({
                        "parameter": "z_wave2", "lead_hours": end_step,
                        "valid_at_utc": (_utc(run_issued_at) + timedelta(hours=end_step)).isoformat(),
                        "value": diagnostics["wave2_amplitude"] * factor, "units": "m",
                        "diagnostic": "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
                        "latitude_deg": diagnostics["latitude_deg"],
                        "n_grid_points": diagnostics["n_grid_points"],
                        "longitude_coverage_deg": diagnostics["longitude_coverage_deg"],
                    })
                rows.append({
                    "parameter": parameter, "lead_hours": end_step,
                    "valid_at_utc": (_utc(run_issued_at) + timedelta(hours=end_step)).isoformat(),
                    "value": value, "units": unit, "diagnostic": diagnostic,
                    "latitude_deg": diagnostics["latitude_deg"],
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
    if bundle["source_id"] != SOURCE_ID or bundle["model_id"] != "gfs":
        raise ValueError("stratosphere_source_or_model_invalid")
    if bundle["stream"] != "pgrb2_0p25" or bundle["product_type"] != "forecast":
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
    if bundle["transport_mirror"] not in {"nomads", "aws_s3"}:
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
        if not math.isfinite(float(item["value"])) or item["units"] not in expected_units[parameter]:
            raise ValueError("stratosphere_value_or_units_invalid")
        if not item.get("diagnostic"):
            raise ValueError("stratosphere_diagnostic_missing")
    return bundle


def _gfs_cycle_candidates(now: datetime):
    latest_possible = _utc(now) - timedelta(hours=4)
    latest_hour = (latest_possible.hour // 6) * 6
    candidate = latest_possible.replace(hour=latest_hour, minute=0, second=0, microsecond=0)
    return [candidate - timedelta(hours=6 * index) for index in range(4)]


async def _download_gfs_step(client, cycle: datetime, step: int) -> bytes:
    filename = f"gfs.t{cycle.hour:02d}z.pgrb2b.0p25.f{step:03d}"
    params = {
        "file": filename,
        "lev_10_mb": "on",
        "var_HGT": "on",
        "var_TMP": "on",
        "var_UGRD": "on",
        "subregion": "",
        "dir": f"/gfs.{cycle:%Y%m%d}/{cycle:%H}/atmos",
    }
    response = await client.get(FILTER_URL, params=params)
    response.raise_for_status()
    content = response.content
    if not content.startswith(b"GRIB") or len(content) < 100:
        preview = " ".join(content[:400].decode("utf-8", errors="replace").split())[:160]
        content_type = response.headers.get("content-type", "unknown")
        content_length = response.headers.get("content-length", "unknown")
        server_date = response.headers.get("date", "unknown")
        final_url = str(getattr(response, "url", "unknown"))
        raise ValueError(
            f"gfs_nomads_filter_returned_non_grib:http_status={response.status_code};"
            f"bytes={len(content)};content_length={content_length};content_type={content_type};"
            f"server_date={server_date};url={final_url};body_preview={preview}"
        )
    return content


def parse_gfs_idx_10hpa(index_text: str, *, object_size: int) -> dict[str, tuple[int, int]]:
    """Return byte ranges for the global 10 hPa UGRD/TMP/HGT messages."""
    if not isinstance(index_text, str) or not index_text.strip():
        raise ValueError("gfs_s3_index_empty")
    if isinstance(object_size, bool) or not isinstance(object_size, int) or object_size <= 0:
        raise ValueError("gfs_s3_object_size_invalid")
    records = []
    for line in index_text.splitlines():
        if not line.strip():
            continue
        fields = line.split(":")
        if len(fields) < 5:
            raise ValueError("gfs_s3_index_record_malformed")
        try:
            offset = int(fields[1])
        except (TypeError, ValueError) as exc:
            raise ValueError("gfs_s3_index_offset_invalid") from exc
        if offset < 0 or offset >= object_size:
            raise ValueError("gfs_s3_index_offset_out_of_bounds")
        records.append({"offset": offset, "variable": fields[3].strip().upper(),
                        "level": fields[4].strip().lower()})
    if not records or any(records[i]["offset"] >= records[i + 1]["offset"]
                          for i in range(len(records) - 1)):
        raise ValueError("gfs_s3_index_offsets_not_strictly_increasing")
    selected = {}
    for index, record in enumerate(records):
        variable = record["variable"]
        if variable not in {"UGRD", "TMP", "HGT"} or record["level"] != "10 mb":
            continue
        if variable in selected:
            raise ValueError(f"gfs_s3_index_duplicate_10hpa_field:{variable}")
        end = records[index + 1]["offset"] - 1 if index + 1 < len(records) else object_size - 1
        size = end - record["offset"] + 1
        is_last_record = index == len(records) - 1
        if size <= 0 or (size > MAX_SELECTED_GRIB_MESSAGE_BYTES and not is_last_record):
            raise ValueError(f"gfs_s3_index_message_size_invalid:{variable}")
        selected[variable] = (record["offset"], end)
    if set(selected) != {"UGRD", "TMP", "HGT"}:
        missing = sorted({"UGRD", "TMP", "HGT"} - set(selected))
        raise ValueError("gfs_s3_index_missing_10hpa_fields:" + ",".join(missing))
    return selected


async def _download_gfs_step_from_s3(client, cycle: datetime, step: int) -> bytes:
    """Fetch only three 10 hPa GRIB messages from NOAA's public AWS mirror."""
    filename = f"gfs.t{cycle.hour:02d}z.pgrb2b.0p25.f{step:03d}"
    object_url = (
        f"{AWS_S3_BASE_URL}/gfs.{cycle:%Y%m%d}/{cycle:%H}/atmos/{filename}"
    )
    index_response = await client.get(object_url + ".idx")
    index_response.raise_for_status()
    index_text = index_response.content.decode("utf-8", errors="replace")
    head_response = await client.head(object_url)
    head_response.raise_for_status()
    try:
        object_size = int(head_response.headers["content-length"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("gfs_s3_object_content_length_missing") from exc
    ranges = parse_gfs_idx_10hpa(index_text, object_size=object_size)
    chunks = []
    for variable in ("UGRD", "TMP", "HGT"):
        start, end = ranges[variable]
        if end - start + 1 > MAX_SELECTED_GRIB_MESSAGE_BYTES:
            header_response = await client.get(
                object_url, headers={"Range": f"bytes={start}-{start + 15}"}
            )
            if header_response.status_code != 206 or len(header_response.content) != 16:
                raise ValueError(f"gfs_s3_grib_header_range_invalid:{variable}")
            header = header_response.content
            if header[:4] != b"GRIB" or header[7] != 2:
                raise ValueError(f"gfs_s3_grib_header_invalid:{variable}")
            message_length = int.from_bytes(header[8:16], "big")
            if message_length < 16 or message_length > MAX_SELECTED_GRIB_MESSAGE_BYTES:
                raise ValueError(f"gfs_s3_grib_message_length_invalid:{variable}")
            end = start + message_length - 1
            if end >= object_size:
                raise ValueError(f"gfs_s3_grib_message_exceeds_object:{variable}")
        response = await client.get(
            object_url, headers={"Range": f"bytes={start}-{end}"}
        )
        if response.status_code != 206:
            raise ValueError(
                f"gfs_s3_range_not_partial:variable={variable};"
                f"http_status={response.status_code}"
            )
        content_range = response.headers.get("content-range", "")
        expected_prefix = f"bytes {start}-{end}/"
        if not content_range.startswith(expected_prefix):
            raise ValueError(f"gfs_s3_content_range_mismatch:{variable}")
        content = response.content
        if len(content) != end - start + 1 or not content.startswith(b"GRIB"):
            raise ValueError(f"gfs_s3_grib_message_invalid:{variable}")
        chunks.append(content)
    payload = b"".join(chunks)
    if not payload.startswith(b"GRIB"):
        raise ValueError("gfs_s3_filtered_payload_not_grib")
    return payload


async def fetch_stratospheric_forecast(*, decoder: Callable = decode_global_grib,
                                       now: datetime | None = None,
                                       transport_mirror: str = "nomads",
                                       client_factory: Callable | None = None,
                                       request_pause_seconds: float = 10.0) -> dict:
    if transport_mirror != "nomads":
        raise ValueError("stratosphere_transport_mirror_invalid")
    import httpx
    current = _utc(now or datetime.now(timezone.utc))
    timeout = httpx.Timeout(60.0, connect=10.0)
    factory = client_factory or httpx.AsyncClient
    async with factory(timeout=timeout, follow_redirects=True) as client:
        cycle = None
        first_payload = None
        selected_mirror = None
        attempts = []
        candidates = [
            candidate for candidate in _gfs_cycle_candidates(current)
            if 0 <= (current - candidate).total_seconds() / 3600 <= MAX_RUN_AGE_HOURS
        ]
        for candidate in candidates:
            if attempts and request_pause_seconds > 0:
                await asyncio.sleep(request_pause_seconds)
            try:
                first_payload = await _download_gfs_step(client, candidate, STEPS_HOURS[0])
                cycle, selected_mirror = candidate, "nomads"
                break
            except Exception as exc:
                attempts.append({
                    "provider": "nomads", "cycle": candidate.isoformat(),
                    "error_type": type(exc).__name__, "detail": str(exc)[:600],
                    "http_status": getattr(getattr(exc, "response", None), "status_code", None),
                })
        if cycle is None:
            for candidate in candidates:
                if attempts and request_pause_seconds > 0:
                    await asyncio.sleep(request_pause_seconds)
                try:
                    first_payload = await _download_gfs_step_from_s3(client, candidate, STEPS_HOURS[0])
                    cycle, selected_mirror = candidate, "aws_s3"
                    break
                except Exception as exc:
                    attempts.append({
                        "provider": "aws_s3", "cycle": candidate.isoformat(),
                        "error_type": type(exc).__name__, "detail": str(exc)[:600],
                        "http_status": getattr(getattr(exc, "response", None), "status_code", None),
                    })
        if cycle is None:
            return {"status": "UNAVAILABLE", "persistable": False,
                    "error_code": "GFS_NO_RECENT_10HPA_CYCLE_FROM_NOMADS_OR_AWS",
                    "attempts": attempts}
        raw_digest = hashlib.sha256()
        raw_bytes = 0
        all_values = []
        with tempfile.TemporaryDirectory(prefix="nieve-gfs-stratosphere-") as directory:
            for index, step in enumerate(STEPS_HOURS):
                if index == 0:
                    content = first_payload
                else:
                    if request_pause_seconds > 0:
                        await asyncio.sleep(request_pause_seconds)
                    content = (await _download_gfs_step(client, cycle, step)
                               if selected_mirror == "nomads"
                               else await _download_gfs_step_from_s3(client, cycle, step))
                raw_bytes += len(content)
                if raw_bytes > MAX_GRIB_BYTES:
                    raise ValueError("gfs_stratosphere_raw_size_exceeds_limit")
                raw_digest.update(f"lead={step};".encode("ascii"))
                raw_digest.update(content)
                path = Path(directory) / f"gfs_f{step:03d}.grib2"
                path.write_bytes(content)
                values = await asyncio.to_thread(decoder, path, run_issued_at=cycle)
                if any(int(item["lead_hours"]) != step for item in values):
                    raise ValueError("gfs_stratosphere_forecast_step_mismatch")
                all_values.extend(values)
        bundle = {
            "status": "AVAILABLE", "persistable": True, "source_id": SOURCE_ID,
            "model_id": "gfs", "model_family": "GFS", "stream": "pgrb2_0p25",
            "product_type": "forecast", "run_issued_at_utc": cycle.isoformat(),
            "retrieved_at_utc": current.isoformat(), "source_url": (SOURCE_URL if selected_mirror == "nomads" else f"{AWS_S3_BASE_URL}/gfs.{cycle:%Y%m%d}/{cycle:%H}/atmos/gfs.t{cycle.hour:02d}z.pgrb2b.0p25.f{STEPS_HOURS[0]:03d}"),
            "transport_mirror": selected_mirror, "raw_sha256": raw_digest.hexdigest(),
            "raw_bytes": raw_bytes, "license_status": LICENSE_STATUS,
            "attribution": ATTRIBUTION, "spatial_support": "GLOBAL_ZONAL_CIRCLE_60N_10HPA",
            "level_hpa": LEVEL_HPA, "values": all_values,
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
    if value < 0:
        return "FORECAST_EASTERLY_WIND_REVERSAL_SIGNAL"
    if value == 0:
        return "FORECAST_NEAR_ZERO_ZONAL_WIND"
    return "FORECAST_WESTERLY_WIND"
