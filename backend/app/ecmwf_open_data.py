"""ECMWF IFS/AIFS open-data adapter; forecasts remain separate from observations.

Downloads bounded GRIB2 selections from an anonymous ECMWF cloud mirror. No data are
fed into the production snow engine by this module. Each run preserves cycle,
model, stream, member, parameter, lead time, units and source-file checksum.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import tempfile
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

SOURCE_ID = "ECMWF_OPEN_DATA"
PRODUCER_URL = "https://www.ecmwf.int/en/forecasts/datasets/open-data"
SOURCE_URL = PRODUCER_URL
VALID_MIRRORS = frozenset({"aws", "google", "azure", "ecmwf"})
MIRROR_SOURCE = os.getenv("ECMWF_OPEN_DATA_SOURCE", "google").strip().lower()
if MIRROR_SOURCE not in VALID_MIRRORS:
    raise RuntimeError("ecmwf_open_data_source_invalid")
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
LICENCE_STATUS = "CC_BY_4_0_COMMERCIAL_REUSE_WITH_ATTRIBUTION_TERMS_TEXT_EXTRACT_CAPTURED"
ATTRIBUTION = (
    "This service is based on data and products of the European Centre for "
    "Medium-Range Weather Forecasts (ECMWF). Copyright © 2026 European Centre "
    "for Medium-Range Weather Forecasts (ECMWF). Source: www.ecmwf.int. "
    "This ECMWF data is published under a Creative Commons Attribution 4.0 "
    "International (CC BY 4.0) licence: https://creativecommons.org/licenses/by/4.0/. "
    "Modified by NivoFusion-Pyrenees. ECMWF does not accept any liability whatsoever "
    "for any error or omission in the data, their availability, or for any loss "
    "or damage arising from their use."
)
DETERMINISTIC_MODELS = (
    {"model_id": "ifs", "model_family": "IFS", "stream": "oper", "product_type": "fc"},
    {"model_id": "aifs-single", "model_family": "AIFS", "stream": "oper", "product_type": "fc"},
)
ENSEMBLE_MODEL = {
    "model_id": "ifs", "model_family": "IFS", "stream": "enfo", "product_type": "pf",
}
DETERMINISTIC_PARAMETERS = ("2t", "tp", "sf", "ssrd", "10u", "10v")
DETERMINISTIC_STEPS_HOURS = (6, 12, 24, 48, 72, 96, 120)
AIFS_STEPS_HOURS = tuple(range(6, 361, 6))
ENSEMBLE_PARAMETERS = ("2t", "tp", "sf")
ENSEMBLE_STEP_HOURS = 24
ENSEMBLE_MEMBERS = tuple(range(1, 51))
GRID_RESOLUTION_DEGREES = 0.25
MAX_GRIB_FILE_BYTES = 256 * 1024 * 1024
MAX_NEAREST_GRID_DISTANCE_KM = 25.0
MAX_RUN_AGE_HOURS = 15.0
MAX_PROBE_RUN_AGE_HOURS = 48.0


def _utc_datetime(value, field: str) -> datetime:
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        raise ValueError(f"{field}_must_be_datetime_or_iso_string")
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _get(codes, handle, key: str, default=None):
    try:
        return codes.codes_get(handle, key)
    except Exception:
        return default


def decode_grib_nearest(
    path: str | Path, *, latitude: float, longitude: float,
    run_issued_at: datetime, model_id: str, model_family: str,
    stream: str, product_type: str, max_distance_km: float = MAX_NEAREST_GRID_DISTANCE_KM,
) -> list[dict]:
    """Decode each GRIB2 field at the nearest grid node; never interpolate."""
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
                units = str(eccodes.codes_get(handle, "units"))
                end_step = int(eccodes.codes_get(handle, "endStep"))
                start_step = int(_get(eccodes, handle, "startStep", 0))
                step_type = str(_get(eccodes, handle, "stepType", "unknown"))
                nearest = eccodes.codes_grib_find_nearest(
                    handle, float(latitude), float(longitude), npoints=1,
                )
                if not nearest:
                    raise ValueError("ecmwf_grib_nearest_gridpoint_unavailable")
                if isinstance(nearest, dict):
                    point = nearest
                    grid_lat = float(point["lat"])
                    grid_lon = float(point["lon"])
                    value = float(point["value"])
                    distance_km = float(point["distance"])
                elif isinstance(nearest, (tuple, list)) and len(nearest) == 5 and not isinstance(nearest[0], dict):
                    # ecCodes Python API returns [outlat, outlon, value, distance, index].
                    def _first(item):
                        return item[0] if hasattr(item, "__len__") and not isinstance(item, (str, bytes)) else item
                    grid_lat, grid_lon, value, distance_km, _ = (
                        float(_first(item)) for item in nearest
                    )
                elif isinstance(nearest, (tuple, list)) and nearest and isinstance(nearest[0], dict):
                    point = nearest[0]
                    grid_lat = float(point["lat"])
                    grid_lon = float(point["lon"])
                    value = float(point["value"])
                    distance_km = float(point["distance"])
                else:
                    raise ValueError("ecmwf_grib_nearest_gridpoint_schema_invalid")
                if not all(math.isfinite(x) for x in (value, grid_lat, grid_lon, distance_km)):
                    raise ValueError("ecmwf_grib_nearest_gridpoint_non_finite")
                if distance_km > max_distance_km:
                    raise ValueError("ecmwf_nearest_gridpoint_outside_spatial_support")
                member_number = _get(eccodes, handle, "number")
                if member_number is None:
                    member_number = _get(eccodes, handle, "perturbationNumber")
                member_id = "control" if member_number is None else str(int(member_number))
                valid_at = run_issued_at + timedelta(hours=end_step)
                rows.append({
                    "member_id": member_id,
                    "run_issued_at_utc": run_issued_at.isoformat(),
                    "parameter": parameter,
                    "step_type": step_type,
                    "step_start_hours": start_step,
                    "step_end_hours": end_step,
                    "step_range": str(_get(eccodes, handle, "stepRange", f"{start_step}-{end_step}")),
                    "valid_at_utc": valid_at.isoformat(),
                    "value": value,
                    "units": units,
                    "grid_latitude": grid_lat,
                    "grid_longitude": grid_lon,
                    "grid_distance_km": distance_km,
                    "spatial_support": "NEAREST_ECMWF_0P25_GRID_NODE_NO_INTERPOLATION",
                    "level_type": str(_get(eccodes, handle, "typeOfLevel", "unknown")),
                    "model_id": model_id,
                    "model_family": model_family,
                    "stream": stream,
                    "product_type": product_type,
                })
            finally:
                eccodes.codes_release(handle)
    if not rows:
        raise ValueError("ecmwf_grib_file_contains_no_decodable_fields")
    return rows


def validate_ecmwf_bundle(bundle: dict, *, allow_probe_only: bool = False) -> dict:
    if not isinstance(bundle, dict) or bundle.get("source_id") != SOURCE_ID:
        raise ValueError("ecmwf_bundle_source_id_invalid")
    probe_bundle = bundle.get("probe_only") is True and bundle.get("persistable") is False
    if bundle.get("status") != "AVAILABLE" or (bundle.get("persistable") is not True and not (allow_probe_only and probe_bundle)):
        raise ValueError("ecmwf_bundle_is_not_persistable")
    bundle_mirror = bundle.get("transport_mirror")
    if bundle_mirror not in {"aws", "google", "azure", "ecmwf"}:
        raise ValueError("ecmwf_bundle_transport_mirror_invalid")
    coordinates = bundle.get("coordinates")
    if not isinstance(coordinates, dict) or set(coordinates) != {"latitude", "longitude"}:
        raise ValueError("ecmwf_bundle_coordinates_invalid")
    latitude, longitude = coordinates["latitude"], coordinates["longitude"]
    if (isinstance(latitude, bool) or isinstance(longitude, bool)
            or not math.isfinite(float(latitude)) or not -90 <= float(latitude) <= 90
            or not math.isfinite(float(longitude)) or not -180 <= float(longitude) <= 180):
        raise ValueError("ecmwf_bundle_coordinates_out_of_range")
    bundle_cycle = _utc_datetime(bundle.get("run_issued_at_utc"), "run_issued_at_utc")
    runs = bundle.get("runs")
    if not isinstance(runs, list) or len(runs) != 3:
        raise ValueError("ecmwf_bundle_must_contain_three_model_products")
    seen_runs = set()
    expected_products = {
        ("ifs", "oper", "fc"),
        ("aifs-single", "oper", "fc"),
        ("ifs", "enfo", "pf"),
    }
    for run in runs:
        if not isinstance(run, dict):
            raise ValueError("ecmwf_run_invalid")
        required = ("source_id", "model_id", "model_family", "stream", "product_type",
                    "dependence_group", "run_issued_at_utc", "retrieved_at_utc",
                    "grid_resolution_degrees", "source_url", "raw_sha256", "raw_bytes",
                    "license_status", "attribution", "values")
        if any(run.get(field) is None for field in required):
            raise ValueError("ecmwf_run_provenance_incomplete")
        if (run["source_id"] != SOURCE_ID or run["dependence_group"] != "ECMWF"
                or run["transport_mirror"] != bundle_mirror):
            raise ValueError("ecmwf_run_source_or_dependence_group_invalid")
        if run["license_status"] != LICENCE_STATUS or not run["attribution"]:
            raise ValueError("ecmwf_run_license_or_attribution_invalid")
        if len(str(run["raw_sha256"])) != 64 or any(c not in "0123456789abcdef" for c in str(run["raw_sha256"])):
            raise ValueError("ecmwf_run_sha256_invalid")
        if isinstance(run["raw_bytes"], bool) or int(run["raw_bytes"]) <= 0:
            raise ValueError("ecmwf_run_raw_bytes_invalid")
        resolution = float(run["grid_resolution_degrees"])
        if not math.isfinite(resolution) or resolution != GRID_RESOLUTION_DEGREES:
            raise ValueError("ecmwf_run_grid_resolution_invalid")
        run_cycle = _utc_datetime(run["run_issued_at_utc"], "run_issued_at_utc")
        if run_cycle != bundle_cycle:
            raise ValueError("ecmwf_forecast_cycles_mixed")
        _utc_datetime(run["retrieved_at_utc"], "retrieved_at_utc")
        run_key = (run["model_id"], run["stream"], run["product_type"])
        if run_key in seen_runs:
            raise ValueError("ecmwf_duplicate_model_product")
        seen_runs.add(run_key)
        values = run["values"]
        if not isinstance(values, list) or not values:
            raise ValueError("ecmwf_run_values_missing")
        seen_values = set()
        for row in values:
            if not isinstance(row, dict):
                raise ValueError("ecmwf_value_invalid")
            required_value = ("member_id", "parameter", "step_start_hours", "step_end_hours",
                              "valid_at_utc", "value", "units", "grid_latitude",
                              "grid_longitude", "grid_distance_km", "spatial_support")
            if any(row.get(field) is None for field in required_value):
                raise ValueError("ecmwf_value_provenance_incomplete")
            if not str(row["member_id"]) or not str(row["parameter"]) or not str(row["units"]) or not str(row["spatial_support"]):
                raise ValueError("ecmwf_value_labels_empty")
            number = row["value"]
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(float(number)):
                raise ValueError("ecmwf_value_non_finite")
            start_step, end_step = row["step_start_hours"], row["step_end_hours"]
            if (isinstance(start_step, bool) or isinstance(end_step, bool)
                    or int(start_step) < 0 or int(end_step) < int(start_step)):
                raise ValueError("ecmwf_step_range_invalid")
            grid_lat, grid_lon, distance = (
                float(row["grid_latitude"]), float(row["grid_longitude"]),
                float(row["grid_distance_km"]),
            )
            if (not all(math.isfinite(x) for x in (grid_lat, grid_lon, distance))
                    or not -90 <= grid_lat <= 90 or not -180 <= grid_lon <= 180
                    or not 0 <= distance <= MAX_NEAREST_GRID_DISTANCE_KM):
                raise ValueError("ecmwf_value_outside_spatial_support")
            _utc_datetime(row["valid_at_utc"], "valid_at_utc")
            value_key = (str(row["member_id"]), str(row["parameter"]),
                         int(start_step), int(end_step))
            if value_key in seen_values:
                raise ValueError("ecmwf_duplicate_forecast_value")
            seen_values.add(value_key)
        if run_key in {("ifs", "oper", "fc"), ("aifs-single", "oper", "fc")}:
            expected_steps = AIFS_STEPS_HOURS if run_key[0] == "aifs-single" else DETERMINISTIC_STEPS_HOURS
            expected = {(parameter, step, "control")
                        for parameter in DETERMINISTIC_PARAMETERS
                        for step in expected_steps}
            found = {(row["parameter"], int(row["step_end_hours"]), str(row["member_id"]))
                     for row in values}
            if not expected.issubset(found):
                raise ValueError("ecmwf_deterministic_product_incomplete")
        if run_key == ("ifs", "enfo", "pf"):
            expected = {(parameter, ENSEMBLE_STEP_HOURS, str(member))
                        for parameter in ENSEMBLE_PARAMETERS for member in ENSEMBLE_MEMBERS}
            found = {(row["parameter"], int(row["step_end_hours"]), str(row["member_id"]))
                     for row in values}
            if found != expected:
                raise ValueError("ecmwf_ensemble_member_or_parameter_incomplete")
    if seen_runs != expected_products:
        raise ValueError("ecmwf_expected_products_missing")
    return bundle

def _default_client_factory(model_id: str, *, source: str | None = None):
    try:
        from ecmwf.opendata import Client
    except ImportError as exc:
        raise RuntimeError("ecmwf_opendata_dependency_unavailable") from exc
    selected_source = (source or MIRROR_SOURCE).strip().lower()
    if selected_source not in VALID_MIRRORS:
        raise ValueError("ecmwf_open_data_source_invalid")
    return Client(
        source=selected_source, model=model_id, resol="0p25",
        maximum_retries=3, retry_after=(5, 30, 2), use_server_retry_after=True,
    )


def _s3_client(config: dict):
    """Create an S3-compatible client without logging or exposing credentials."""
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise RuntimeError("ecmwf_s3_archive_dependency_unavailable") from exc
    required = ("endpoint_url", "bucket", "access_key_id", "secret_access_key")
    if any(not str(config.get(key, "")).strip() for key in required):
        raise ValueError("ecmwf_s3_archive_configuration_incomplete")
    return boto3.client(
        "s3",
        endpoint_url=config["endpoint_url"],
        region_name=config.get("region") or "auto",
        aws_access_key_id=config["access_key_id"],
        aws_secret_access_key=config["secret_access_key"],
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": config.get("addressing_style", "virtual")},
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def _s3_archive_keys(model: dict, cycle: datetime, digest: str, mirror: str) -> tuple[str, str]:
    archive_name = (
        f"ecmwf/{cycle:%Y/%m/%d}/"
        f"{model['model_id']}-{model['stream']}-{model['product_type']}-"
        f"{mirror}-{cycle:%Y%m%d%H}-{digest[:12]}.grib2"
    )
    return archive_name, archive_name + ".json"


def _upload_s3_archive(target: Path, *, config: dict, key: str, manifest_key: str,
                       manifest: dict, digest: str, size: int) -> None:
    client = _s3_client(config)
    try:
        existing = client.head_object(Bucket=config["bucket"], Key=key)
    except Exception as exc:
        response = getattr(exc, "response", {})
        code = str(response.get("Error", {}).get("Code", ""))
        if code not in {"404", "NoSuchKey", "NotFound"}:
            raise RuntimeError("ecmwf_s3_archive_head_failed") from exc
        existing = None
    if existing is None:
        client.upload_file(
            str(target), config["bucket"], key,
            ExtraArgs={
                "ContentType": "application/x-grib",
                "Metadata": {"sha256": digest, "source": SOURCE_ID},
            },
        )
    else:
        metadata = existing.get("Metadata", {})
        if int(existing.get("ContentLength", -1)) != size or metadata.get("sha256") != digest:
            raise RuntimeError("ecmwf_s3_archive_immutable_object_conflict")
    try:
        client.head_object(Bucket=config["bucket"], Key=manifest_key)
        manifest_response = client.get_object(Bucket=config["bucket"], Key=manifest_key)
        stored_manifest = json.loads(manifest_response["Body"].read().decode("utf-8"))
        immutable_fields = (
            "source_id", "model_id", "model_family", "stream", "product_type",
            "run_issued_at_utc", "source_url", "transport_mirror", "file",
            "bytes", "sha256", "grid_resolution_degrees", "license_status", "attribution",
        )
        if any(stored_manifest.get(field) != manifest.get(field) for field in immutable_fields):
            raise RuntimeError("ecmwf_s3_archive_immutable_manifest_conflict")
    except Exception as exc:
        response = getattr(exc, "response", {})
        code = str(response.get("Error", {}).get("Code", ""))
        if code not in {"404", "NoSuchKey", "NotFound"}:
            if isinstance(exc, RuntimeError) and str(exc).startswith("ecmwf_s3_archive_immutable_manifest_conflict"):
                raise
            raise RuntimeError("ecmwf_s3_archive_manifest_read_failed") from exc
        body = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        client.put_object(
            Bucket=config["bucket"], Key=manifest_key, Body=body,
            ContentType="application/json",
            Metadata={"sha256": hashlib.sha256(body).hexdigest(), "source": SOURCE_ID},
        )
    head = client.head_object(Bucket=config["bucket"], Key=key)
    if int(head.get("ContentLength", -1)) != size or head.get("Metadata", {}).get("sha256") != digest:
        raise RuntimeError("ecmwf_s3_archive_post_upload_verification_failed")


def verify_s3_archive_bundle(bundle: dict, config: dict) -> None:
    """Verify every archived GRIB and its JSON provenance manifest from object storage."""
    client = _s3_client(config)
    for run in bundle.get("runs", []):
        key = run.get("raw_archive_file")
        if not isinstance(key, str) or not key.startswith("ecmwf/") or ".." in Path(key).parts:
            raise RuntimeError("ecmwf_s3_archive_key_invalid")
        try:
            head = client.head_object(Bucket=config["bucket"], Key=key)
            response = client.get_object(Bucket=config["bucket"], Key=key + ".json")
            manifest = json.loads(response["Body"].read().decode("utf-8"))
        except Exception as exc:
            raise RuntimeError("ecmwf_s3_archive_object_or_manifest_missing") from exc
        if (int(head.get("ContentLength", -1)) != int(run["raw_bytes"])
                or head.get("Metadata", {}).get("sha256") != run["raw_sha256"]
                or manifest.get("file") != key
                or int(manifest.get("bytes", -1)) != int(run["raw_bytes"])
                or manifest.get("sha256") != run["raw_sha256"]
                or manifest.get("transport_mirror") != run["transport_mirror"]):
            raise RuntimeError("ecmwf_s3_archive_integrity_verification_failed")


def _retrieve_product(
    client, *, request: dict, model: dict, cycle: datetime,
    latitude: float, longitude: float, decoder: Callable = decode_grib_nearest,
    raw_archive_dir: Path | None = None,
    raw_archive_s3: dict | None = None,
    transport_mirror: str | None = None,
) -> dict:
    selected_mirror = (transport_mirror or MIRROR_SOURCE).strip().lower()
    if selected_mirror not in VALID_MIRRORS:
        raise ValueError("ecmwf_open_data_source_invalid")
    with tempfile.TemporaryDirectory(prefix="nivo-ecmwf-") as directory:
        target = Path(directory) / "forecast.grib2"
        client.retrieve(**request, target=str(target))
        if not target.is_file():
            raise ValueError("ecmwf_grib_download_missing")
        size = target.stat().st_size
        if size <= 0 or size > MAX_GRIB_FILE_BYTES:
            raise ValueError("ecmwf_grib_download_size_out_of_bounds")
        digest = _sha256_file(target)
        archive_name = None
        if raw_archive_dir is not None:
            # Write to a temporary file on the same filesystem, fsync, then
            # atomically replace. This prevents a crash from leaving a partial
            # GRIB under its final name.
            raw_archive_dir = Path(raw_archive_dir).expanduser()
            raw_archive_dir.mkdir(parents=True, exist_ok=True)
            archive_name = (
                f"{model['model_id']}-{model['stream']}-{model['product_type']}-"
                f"{selected_mirror}-{cycle.strftime('%Y%m%d%H')}-{digest[:12]}.grib2"
            )
            archive_target = raw_archive_dir / archive_name
            temporary_target = None
            try:
                with tempfile.NamedTemporaryFile(
                    prefix=f".{archive_name}.", suffix=".part",
                    dir=str(raw_archive_dir), delete=False,
                ) as archived:
                    temporary_target = Path(archived.name)
                    with target.open("rb") as source:
                        shutil.copyfileobj(source, archived, length=1024 * 1024)
                    archived.flush()
                    os.fsync(archived.fileno())
                if temporary_target.stat().st_size != size or _sha256_file(temporary_target) != digest:
                    raise ValueError("ecmwf_raw_archive_integrity_mismatch")
                os.replace(temporary_target, archive_target)
                directory_fd = os.open(str(raw_archive_dir), os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
                if archive_target.stat().st_size != size or _sha256_file(archive_target) != digest:
                    raise ValueError("ecmwf_raw_archive_post_replace_integrity_mismatch")
                manifest = {
                    "source_id": SOURCE_ID,
                    "model_id": model["model_id"],
                    "model_family": model["model_family"],
                    "stream": model["stream"],
                    "product_type": model["product_type"],
                    "run_issued_at_utc": cycle.isoformat(),
                    "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                    "source_url": SOURCE_URL,
                    "transport_mirror": selected_mirror,
                    "file": archive_name,
                    "bytes": size,
                    "sha256": digest,
                    "licence_status": LICENCE_STATUS,
                    "attribution": ATTRIBUTION,
                }
                manifest_target = archive_target.with_suffix(archive_target.suffix + ".json")
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", prefix=f".{manifest_target.name}.",
                    suffix=".part", dir=str(raw_archive_dir), delete=False,
                ) as manifest_file:
                    manifest_temp = Path(manifest_file.name)
                    json.dump(manifest, manifest_file, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                    manifest_file.write("\n")
                    manifest_file.flush()
                    os.fsync(manifest_file.fileno())
                os.replace(manifest_temp, manifest_target)
                directory_fd = os.open(str(raw_archive_dir), os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            finally:
                for temporary in (temporary_target, locals().get("manifest_temp")):
                    if temporary is not None:
                        try:
                            Path(temporary).unlink(missing_ok=True)
                        except OSError:
                            pass
        if raw_archive_s3 is not None:
            archive_name, manifest_key = _s3_archive_keys(model, cycle, digest, selected_mirror)
            manifest = {
                "source_id": SOURCE_ID, "model_id": model["model_id"],
                "model_family": model["model_family"], "stream": model["stream"],
                "product_type": model["product_type"], "run_issued_at_utc": cycle.isoformat(),
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "source_url": SOURCE_URL, "transport_mirror": selected_mirror,
                "file": archive_name, "manifest_file": manifest_key,
                "bytes": size, "sha256": digest, "grid_resolution_degrees": GRID_RESOLUTION_DEGREES,
                "license_status": LICENCE_STATUS, "attribution": ATTRIBUTION,
            }
            _upload_s3_archive(
                target, config=raw_archive_s3, key=archive_name,
                manifest_key=manifest_key, manifest=manifest, digest=digest, size=size,
            )
        values = decoder(
            target, latitude=latitude, longitude=longitude,
            run_issued_at=cycle, model_id=model["model_id"],
            model_family=model["model_family"], stream=model["stream"],
            product_type=model["product_type"],
        )
    return {
        **model,
        "source_id": SOURCE_ID,
        "source_url": SOURCE_URL,
        "run_issued_at_utc": cycle.isoformat(),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "grid_resolution_degrees": GRID_RESOLUTION_DEGREES,
        "raw_sha256": digest,
        "raw_bytes": size,
        "raw_archive_file": archive_name,
        "raw_archive_backend": "s3" if raw_archive_s3 is not None else ("filesystem" if raw_archive_dir is not None else None),
        "license_status": LICENCE_STATUS,
        "attribution": ATTRIBUTION,
        "dependence_group": "ECMWF",
        "transport_mirror": selected_mirror,
        "values": values,
    }


async def fetch_ecmwf_open_data(
    latitude: float, longitude: float, *,
    client_factory: Callable | None = None,
    decoder: Callable = decode_grib_nearest,
    now: datetime | None = None,
    raw_archive_dir: Path | None = None,
    raw_archive_s3: dict | None = None,
    cycle_lag_hours: int = 0,
    probe_only: bool = False,
    transport_mirror: str | None = None,
) -> dict:
    """Fetch same-cycle IFS control, AIFS Single and IFS 50-member ensemble.

    The three products remain distinct. IFS control and IFS ENS are one model
    family; IFS and AIFS share the ECMWF provider/dependence group and are not
    assumed statistically independent. cycle_lag_hours selects an older
    common six-hour cycle for repeatability probes; zero selects the newest common cycle.
    """
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        raise ValueError("coordinates_must_be_finite_numbers")
    latitude, longitude = float(latitude), float(longitude)
    if not math.isfinite(latitude) or not -90 <= latitude <= 90:
        raise ValueError("latitude_out_of_range")
    if not math.isfinite(longitude) or not -180 <= longitude <= 180:
        raise ValueError("longitude_out_of_range")
    if not isinstance(probe_only, bool):
        raise ValueError("ecmwf_probe_only_must_be_boolean")
    if (isinstance(cycle_lag_hours, bool) or not isinstance(cycle_lag_hours, int)
            or cycle_lag_hours < 0 or cycle_lag_hours % 6 != 0
            or cycle_lag_hours > MAX_PROBE_RUN_AGE_HOURS):
        raise ValueError("ecmwf_cycle_lag_hours_must_be_non_negative_six_hour_multiple_within_probe_age_limit")
    if cycle_lag_hours > 0 and not probe_only:
        raise ValueError("ecmwf_older_cycle_selection_requires_probe_only")
    mirror = (transport_mirror or MIRROR_SOURCE).strip().lower()
    if mirror not in VALID_MIRRORS:
        raise ValueError("ecmwf_open_data_source_invalid")
    factory = client_factory or (lambda model_id: _default_client_factory(model_id, source=mirror))
    models = [*DETERMINISTIC_MODELS, ENSEMBLE_MODEL]
    clients = [factory(model["model_id"]) for model in models]
    latest_requests = (
        {"stream": "oper", "type": "fc", "param": "2t", "step": 24},
        {"stream": "oper", "type": "fc", "param": "2t", "step": 24},
        {"stream": "enfo", "type": "pf", "param": "2t", "step": 24},
    )
    cycles = []
    for client, request in zip(clients, latest_requests):
        latest = await asyncio.to_thread(client.latest, **request)
        cycles.append(_utc_datetime(latest, "latest_cycle"))
    if any(cycle.minute != 0 or cycle.hour not in {0, 6, 12, 18} for cycle in cycles):
        return {
            "status": "INVALID_PROVIDER_CYCLE", "source_id": SOURCE_ID, "transport_mirror": mirror,
            "cycles_utc": [cycle.isoformat() for cycle in cycles],
            "persistable": False, "runs": [],
        }
    # Select the newest cycle common to all products, optionally shifted back by
    # an explicit six-hour multiple. Exact same-cycle retrieval remains mandatory.
    # A missing older product fails the full bundle rather than mixing cycles.
    cycle = min(cycles) - timedelta(hours=cycle_lag_hours)
    fetched_at = _utc_datetime(now or datetime.now(timezone.utc), "now")
    run_age_hours = (fetched_at - cycle).total_seconds() / 3600
    if run_age_hours < -0.25:
        return {"status": "FUTURE_CYCLE", "source_id": SOURCE_ID, "transport_mirror": mirror, "runs": [], "persistable": False}
    age_limit_hours = MAX_PROBE_RUN_AGE_HOURS if probe_only else MAX_RUN_AGE_HOURS
    if run_age_hours > age_limit_hours:
        return {
            "status": "STALE", "source_id": SOURCE_ID, "transport_mirror": mirror,
            "run_issued_at_utc": cycle.isoformat(),
            "run_age_hours": run_age_hours, "runs": [], "persistable": False,
        }

    date_arg, time_arg = cycle.strftime("%Y%m%d"), int(cycle.hour)
    requests = (
        {
            "date": date_arg, "time": time_arg, "stream": "oper", "type": "fc",
            "param": list(DETERMINISTIC_PARAMETERS), "step": list(DETERMINISTIC_STEPS_HOURS),
        },
        {
            "date": date_arg, "time": time_arg, "stream": "oper", "type": "fc",
            "param": list(DETERMINISTIC_PARAMETERS), "step": list(AIFS_STEPS_HOURS),
        },
        {
            "date": date_arg, "time": time_arg, "stream": "enfo", "type": "pf",
            "param": list(ENSEMBLE_PARAMETERS), "step": [ENSEMBLE_STEP_HOURS],
            "number": list(ENSEMBLE_MEMBERS),
        },
    )
    runs = []
    for client, model, request in zip(clients, models, requests):
        try:
            run = await asyncio.to_thread(
                _retrieve_product, client, request=request, model=model, cycle=cycle,
                latitude=latitude, longitude=longitude, decoder=decoder,
                raw_archive_dir=raw_archive_dir, raw_archive_s3=raw_archive_s3,
                transport_mirror=mirror,
            )
        except Exception as exc:
            return {
                "status": "COMMON_CYCLE_UNAVAILABLE", "source_id": SOURCE_ID, "transport_mirror": mirror,
                "selected_cycle_utc": cycle.isoformat(),
                "latest_cycles_utc": [item.isoformat() for item in cycles],
                "failed_product": model["model_id"],
                "error_type": type(exc).__name__,
                "persistable": False, "runs": [],
            }
        runs.append(run)

    # Fail closed if deterministic products are incomplete or the 50-member
    # ensemble is incomplete for any requested parameter at the selected step.
    for run in runs[:2]:
        found = {(row["parameter"], int(row["step_end_hours"])) for row in run["values"]}
        expected_steps = AIFS_STEPS_HOURS if run["model_id"] == "aifs-single" else DETERMINISTIC_STEPS_HOURS
        expected = {(param, step) for param in DETERMINISTIC_PARAMETERS for step in expected_steps}
        if not expected.issubset(found):
            return {
                "status": "INCOMPLETE_DETERMINISTIC_PRODUCT", "source_id": SOURCE_ID, "transport_mirror": mirror,
                "model_id": run["model_id"], "missing_fields": sorted(expected - found),
                "persistable": False, "runs": [],
            }
    ensemble = runs[2]
    for parameter in ENSEMBLE_PARAMETERS:
        members = {
            row["member_id"] for row in ensemble["values"]
            if row["parameter"] == parameter and int(row["step_end_hours"]) == ENSEMBLE_STEP_HOURS
        }
        if members != {str(number) for number in ENSEMBLE_MEMBERS}:
            return {
                "status": "INCOMPLETE_ENSEMBLE", "source_id": SOURCE_ID, "transport_mirror": mirror,
                "parameter": parameter, "members_found": len(members),
                "persistable": False, "runs": [],
            }

    bundle = {
        "status": "AVAILABLE", "source_id": SOURCE_ID,
        "provider": "European Centre for Medium-Range Weather Forecasts",
        "source_url": SOURCE_URL, "transport_mirror": mirror, "license_status": LICENCE_STATUS,
        "attribution": ATTRIBUTION, "dependence_group": "ECMWF",
        "coordinates": {"latitude": latitude, "longitude": longitude},
        "run_issued_at_utc": cycle.isoformat(),
        "latest_cycles_utc": [item.isoformat() for item in cycles],
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_age_hours": run_age_hours, "grid_resolution_degrees": GRID_RESOLUTION_DEGREES,
        "cycle_lag_hours": cycle_lag_hours,
        "cycle_selection_method": "LATEST_COMMON_CYCLE" if cycle_lag_hours == 0 else "OLDER_COMMON_CYCLE_PROBE",
        "persistable": not probe_only, "probe_only": probe_only, "runs": runs,
    }
    return validate_ecmwf_bundle(bundle, allow_probe_only=probe_only)


async def fetch_aifs_single(
    latitude: float, longitude: float, *,
    client_factory: Callable | None = None,
    decoder: Callable = decode_grib_nearest,
    now: datetime | None = None,
    raw_archive_dir: Path | None = None,
    raw_archive_s3: dict | None = None,
    transport_mirror: str | None = None,
) -> dict:
    """Fetch one AIFS Single run only, with an exact 60-lead six-hour horizon."""
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        raise ValueError("coordinates_must_be_finite_numbers")
    latitude, longitude = float(latitude), float(longitude)
    if not math.isfinite(latitude) or not -90 <= latitude <= 90:
        raise ValueError("latitude_out_of_range")
    if not math.isfinite(longitude) or not -180 <= longitude <= 180:
        raise ValueError("longitude_out_of_range")
    mirror = (transport_mirror or MIRROR_SOURCE).strip().lower()
    if mirror not in VALID_MIRRORS:
        raise ValueError("ecmwf_open_data_source_invalid")
    factory = client_factory or (lambda model_id: _default_client_factory(model_id, source=mirror))
    client = factory("aifs-single")
    latest = await asyncio.to_thread(
        client.latest, stream="oper", type="fc", param="2t", step=24,
    )
    cycle = _utc_datetime(latest, "latest_cycle")
    fetched_at = _utc_datetime(now or datetime.now(timezone.utc), "now")
    age_hours = (fetched_at - cycle).total_seconds() / 3600
    if age_hours < -0.25 or age_hours > MAX_RUN_AGE_HOURS:
        raise RuntimeError("aifs_latest_cycle_unavailable_or_stale")
    model = {"model_id":"aifs-single","model_family":"AIFS","stream":"oper","product_type":"fc"}
    request = {
        "date": cycle.strftime("%Y%m%d"), "time": int(cycle.hour),
        "stream":"oper", "type":"fc", "param":list(DETERMINISTIC_PARAMETERS),
        "step":list(AIFS_STEPS_HOURS),
    }
    run = await asyncio.to_thread(
        _retrieve_product, client, request=request, model=model, cycle=cycle,
        latitude=latitude, longitude=longitude, decoder=decoder,
        raw_archive_dir=raw_archive_dir, raw_archive_s3=raw_archive_s3,
        transport_mirror=mirror,
    )
    found = {
        (row.get("parameter"), int(row.get("step_end_hours", -1)), str(row.get("member_id")))
        for row in run["values"]
    }
    expected = {
        (parameter, step, "control")
        for parameter in DETERMINISTIC_PARAMETERS for step in AIFS_STEPS_HOURS
    }
    if found != expected:
        raise ValueError("aifs_single_product_incomplete_or_extra_fields")
    for row in run["values"]:
        expected_valid = cycle + timedelta(hours=int(row["step_end_hours"]))
        if _utc_datetime(row["valid_at_utc"], "valid_at_utc") != expected_valid:
            raise ValueError("aifs_valid_time_does_not_match_cycle_and_lead")
    return {
        "status":"AVAILABLE", "source_id":SOURCE_ID, "provider":"ECMWF AIFS Single",
        "source_url":SOURCE_URL, "transport_mirror":mirror, "license_status":LICENCE_STATUS,
        "attribution":ATTRIBUTION, "coordinates":{"latitude":latitude,"longitude":longitude},
        "run_issued_at_utc":cycle.isoformat(), "retrieved_at_utc":fetched_at.isoformat(),
        "run_age_hours":age_hours, "grid_resolution_degrees":GRID_RESOLUTION_DEGREES,
        "persistable":True, "run":run,
    }
