"""Persistent, provenance-first CLMS SCE 500 m raster-window ingestion.

This first operational connector stores small native GeoTIFF windows from the
public CLMS SCE Europe COGs. It never labels satellite fractional snow cover as
snow depth, SWE, ground truth, or piste-level measurement.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import hmac
import io
import json
import logging
import math
import os
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, Header, HTTPException

from . import continuous_store

logger = logging.getLogger("nivo.clms_raster")
router = APIRouter(prefix="/api/ingestion/clms-raster", tags=["CLMS raster ingestion"])

CATALOGUE_URL = (
    "https://s3.waw3-1.cloudferro.com/swift/v1/CatalogueCSV/bio-geophysical/"
    "snow_cover_extent/sce_europe_500m_daily_v1/sce_europe_500m_daily_v1_cog.csv"
)
ALLOWED_COG_HOSTS = frozenset({
    "eodata.dataspace.copernicus.eu",
    "eodata.ams.dataspace.copernicus.eu",
})
EODATA_S3_ENDPOINT = "eodata.dataspace.copernicus.eu"
EODATA_S3_BUCKET = "eodata"
DATASET_ID = "clms_sce_europe_500m_daily_v1"
DOI = "10.2909/e2dd658f-8835-4b17-bcd5-eeb921a79a61"
SOURCE_ID = "COPERNICUS_CLMS_SCE_EUROPE_500M"
SOURCE_SEMANTICS = "SATELLITE_DERIVED_FRACTIONAL_SNOW_COVER"
SCALE = 1.0
OFFSET = -100.0
FLAGS = {
    0: "OUTSIDE_AREA_OF_INTEREST",
    20: "WATER_MASK",
    21: "LAKE_MASK",
    22: "RIVER_MASK",
    30: "CLOUD_MASK",
    251: "POLAR_NIGHT",
    254: "INPUT_DATA_ERROR",
    255: "NO_DATA",
}
# Station positions are loaded from the published ERHIN source dataset at runtime.
STATION_IDS = ("N002", "N004")
STATION_REGISTRY_FILENAME = "erhin_published_annual_accumulation_2008_2013.json"
WINDOW_HALF_WIDTH_M = 10_000.0
MAX_WINDOW_PIXELS = 20_000
MAX_DATES_PER_RUN = 3
MAX_CONCURRENT_RASTER_READS = 4
MAX_STALE_BACKFILL_DAYS = 90
MAX_CATALOGUE_BYTES = 50 * 1024 * 1024
_scheduler_task: asyncio.Task | None = None
_scheduler_stop: asyncio.Event | None = None


def _load_station_registry() -> dict[str, dict]:
    configured = Path(os.getenv(
        "ERHIN_PUBLISHED_DATASET_PATH",
        f"/app/data/{STATION_REGISTRY_FILENAME}",
    )).expanduser()
    source_path = configured
    if not source_path.is_file():
        repository_path = Path(__file__).resolve().parents[2] / "data" / STATION_REGISTRY_FILENAME
        if repository_path.is_file():
            source_path = repository_path
        else:
            raise RuntimeError("erhin_published_station_registry_not_found")
    try:
        document = json.loads(source_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("erhin_published_station_registry_invalid") from exc
    registry = {}
    for item in document.get("stations", []):
        station_id = str(item.get("id", ""))
        if station_id not in STATION_IDS:
            continue
        try:
            longitude = float(item["lon"])
            latitude = float(item["lat"])
            elevation = float(item["elevation_m"])
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError(f"erhin_station_coordinates_invalid:{station_id}") from exc
        if not (math.isfinite(longitude) and math.isfinite(latitude)
                and -180 <= longitude <= 180 and -90 <= latitude <= 90
                and math.isfinite(elevation)):
            raise RuntimeError(f"erhin_station_coordinates_out_of_range:{station_id}")
        registry[station_id] = {
            "id": station_id,
            "name": str(item.get("name") or station_id),
            "longitude": longitude,
            "latitude": latitude,
            "elevation_m": elevation,
        }
    if set(registry) != set(STATION_IDS):
        raise RuntimeError("erhin_published_station_registry_missing_required_stations")
    return registry


def _eodata_credentials_configured() -> bool:
    return bool(
        os.getenv("CLMS_S3_ACCESS_KEY_ID", "").strip()
        and os.getenv("CLMS_S3_SECRET_ACCESS_KEY", "").strip()
    )


def _storage_mount_verified() -> bool:
    if os.getenv("CLMS_RASTER_STORAGE_PERSISTENT", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        return False
    mount = Path(os.getenv("CLMS_RASTER_VOLUME_MOUNT", "/var/lib/nieve-raster")).expanduser().resolve()
    root = Path(os.getenv("CLMS_RASTER_ROOT", "/var/lib/nieve-raster/clms")).expanduser().resolve()
    return mount.is_mount() and (root == mount or mount in root.parents)


def _storage_root() -> Path:
    if not _storage_mount_verified():
        raise RuntimeError("clms_persistent_volume_mount_not_verified")
    root = Path(os.getenv("CLMS_RASTER_ROOT", "/var/lib/nieve-raster/clms")).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    probe = root / ".write_probe"
    probe.write_bytes(b"ok")
    probe.unlink()
    return root


def parse_catalogue(csv_text: str) -> list[dict[str, str]]:
    header = next((line for line in csv_text.splitlines() if line.strip()), "")
    counts = {delimiter: header.count(delimiter) for delimiter in (";", ",", "\t")}
    delimiter = max(counts, key=counts.get)
    if counts[delimiter] == 0:
        delimiter = ","
    rows = list(csv.DictReader(io.StringIO(csv_text), delimiter=delimiter))
    if not rows:
        raise ValueError("clms_sce_catalogue_has_no_rows")
    return rows


def row_date(row: dict[str, str]) -> date | None:
    priority_groups = (
        {"nominal_date", "date", "datetime", "acquisition_date", "contentdate", "content_date", "content_date_start", "valid_date"},
        {"filename", "file_name", "s3_path", "path", "url", "name"},
        set(row),
    )
    for keys in priority_groups:
        candidates: list[date] = []
        for key, value in row.items():
            if key.casefold() not in keys and keys != set(row):
                continue
            raw = str(value or "")
            for token in re.findall(r"(?<!\d)(20\d{2})[-_/]?(\d{2})[-_/]?(\d{2})(?!\d)", raw):
                try:
                    candidates.append(date(int(token[0]), int(token[1]), int(token[2])))
                except ValueError:
                    continue
        if candidates:
            return max(candidates)
    return None


def _classify_ingestion_status(
    assets: list[dict], errors: list[dict], candidate_dates: list[date], *, stale: bool = False,
) -> str:
    if not candidate_dates:
        return "NO_RECENT_PRODUCTS"
    if not assets:
        return "UNAVAILABLE"
    if stale:
        return "STALE_DEGRADED" if errors else "STALE_DATA"
    return "DEGRADED" if errors else "ONLINE"


def candidate_cog_urls(row: dict[str, str]) -> list[str]:
    urls: list[str] = []
    for value in row.values():
        raw = str(value or "").strip()
        if not raw:
            continue
        if raw.startswith("s3://eodata/"):
            object_key = raw.removeprefix("s3://eodata/")
            if not object_key or ".." in object_key.split("/") or "\\" in object_key:
                continue
            urls.append(raw)
            continue
        if raw.startswith("https://"):
            url = raw
        elif raw.startswith("/"):
            url = urljoin(CATALOGUE_URL, raw)
        elif raw.lower().split("?", 1)[0].endswith((".tif", ".tiff")):
            url = urljoin(CATALOGUE_URL, raw)
        else:
            continue
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_COG_HOSTS:
            continue
        if not parsed.path.startswith("/eodata/"):
            continue
        if parsed.hostname in {
            "eodata.dataspace.copernicus.eu",
            "eodata.ams.dataspace.copernicus.eu",
        }:
            # Route CDSE object URLs through authenticated /vsis3/ access.
            # The endpoint host itself is not an anonymous HTTPS file server.
            object_key = parsed.path.removeprefix("/eodata/")
            if not object_key or ".." in object_key.split("/") or "\\" in object_key:
                continue
            urls.append(f"s3://eodata/{object_key}")
        else:
            urls.append(url)
    return list(dict.fromkeys(urls))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _decode_counts(values) -> tuple[int, dict[str, int], int]:
    import numpy as np

    raw = np.asarray(values)
    valid = (raw >= 100) & (raw <= 200)
    flags: dict[str, int] = {}
    for value, label in FLAGS.items():
        count = int(np.count_nonzero(raw == value))
        if count:
            flags[label] = count
    unknown = int(np.count_nonzero(~valid & ~np.isin(raw, list(FLAGS))))
    if unknown:
        flags["UNKNOWN_RAW_CODE"] = unknown
    return int(np.count_nonzero(valid)), flags, int(raw.size)


def _complete_window_bounds(requested, raster_width: int, raster_height: int) -> tuple[int, int, int, int]:
    """Return integer pixel bounds only when the full requested AOI is covered."""
    col0 = math.floor(requested.col_off)
    row0 = math.floor(requested.row_off)
    col1 = math.ceil(requested.col_off + requested.width)
    row1 = math.ceil(requested.row_off + requested.height)
    if col0 < 0 or row0 < 0 or col1 > raster_width or row1 > raster_height:
        raise ValueError("clms_sce_aoi_partial_coverage")
    if col1 <= col0 or row1 <= row0:
        raise ValueError("clms_sce_aoi_empty_coverage")
    return col0, row0, col1, row1


def _extract_station_window(
    url: str, station_id: str, acquired_on: date, root: Path, station: dict,
) -> dict:
    import numpy as np
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import from_bounds
    target_dir = root / DATASET_ID / acquired_on.isoformat()
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{station_id}.tif"
    sidecar = target.with_suffix(".json")
    if target.is_file() and sidecar.is_file():
        try:
            previous = json.loads(sidecar.read_text(encoding="utf-8"))
            if previous.get("source_url") == url and previous.get("sha256") == _sha256_file(target):
                return {**previous, "ingestion_status": "ALREADY_PRESENT"}
        except (OSError, ValueError, TypeError):
            pass

    source_path = "/vsicurl/" + url
    raster_env = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "GDAL_HTTP_MULTIRANGE": "YES",
        "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
    }
    if url.startswith("s3://"):
        parsed_s3 = urlparse(url)
        access_key = os.getenv("CLMS_S3_ACCESS_KEY_ID", "").strip()
        secret_key = os.getenv("CLMS_S3_SECRET_ACCESS_KEY", "").strip()
        if parsed_s3.netloc != EODATA_S3_BUCKET:
            raise ValueError("clms_s3_bucket_not_allowed")
        if not access_key or not secret_key:
            raise RuntimeError("clms_s3_credentials_not_configured")
        source_path = "/vsis3/" + parsed_s3.netloc + parsed_s3.path
        raster_env.update({
            "AWS_ACCESS_KEY_ID": access_key,
            "AWS_SECRET_ACCESS_KEY": secret_key,
            "AWS_S3_ENDPOINT": EODATA_S3_ENDPOINT,
            "AWS_REGION": "default",
            "AWS_VIRTUAL_HOSTING": "FALSE",
            "AWS_HTTPS": "YES",
            "AWS_NO_SIGN_REQUEST": "NO",
        })
        session_token = os.getenv("CLMS_S3_SESSION_TOKEN", "").strip()
        if session_token:
            raster_env["AWS_SESSION_TOKEN"] = session_token
    with rasterio.Env(**raster_env):
        with rasterio.open(source_path) as source:
            if source.crs is None or source.count != 1:
                raise ValueError("clms_sce_cog_requires_crs_and_one_band")
            to_metric = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
            to_source = Transformer.from_crs("EPSG:25830", source.crs, always_xy=True)
            center_x, center_y = to_metric.transform(station["longitude"], station["latitude"])
            center_source_x, center_source_y = to_source.transform(center_x, center_y)
            center_row, center_col = source.index(center_source_x, center_source_y)
            if not (0 <= center_row < source.height and 0 <= center_col < source.width):
                raise ValueError("clms_sce_station_outside_cog_coverage")
            corners = [
                to_source.transform(center_x - WINDOW_HALF_WIDTH_M, center_y - WINDOW_HALF_WIDTH_M),
                to_source.transform(center_x - WINDOW_HALF_WIDTH_M, center_y + WINDOW_HALF_WIDTH_M),
                to_source.transform(center_x + WINDOW_HALF_WIDTH_M, center_y - WINDOW_HALF_WIDTH_M),
                to_source.transform(center_x + WINDOW_HALF_WIDTH_M, center_y + WINDOW_HALF_WIDTH_M),
            ]
            bounds = (
                min(point[0] for point in corners),
                min(point[1] for point in corners),
                max(point[0] for point in corners),
                max(point[1] for point in corners),
            )
            requested = from_bounds(*bounds, transform=source.transform)
            col0, row0, col1, row1 = _complete_window_bounds(
                requested, source.width, source.height,
            )
            width, height = col1 - col0, row1 - row0
            if width * height > MAX_WINDOW_PIXELS:
                raise ValueError("clms_sce_window_exceeds_pixel_limit")
            from rasterio.windows import Window
            window = Window(col0, row0, width, height)
            masked = source.read(1, window=window, masked=True)
            mask = np.ma.getmaskarray(masked)
            raw = np.asarray(masked.data)
            source_crs = str(source.crs)
            source_resolution = list(source.res)
            source_nodata = source.nodata
            source_dtype = str(source.dtypes[0])
            valid_count, flag_counts, total_count = _decode_counts(raw[~mask])
            if total_count == 0:
                raise ValueError("clms_sce_window_contains_no_unmasked_pixels")
            profile = source.profile.copy()
            profile.pop("blockxsize", None)
            profile.pop("blockysize", None)
            profile.update(
                driver="GTiff",
                width=width,
                height=height,
                count=1,
                transform=source.window_transform(window),
                compress="DEFLATE",
                tiled=False,
                BIGTIFF="IF_SAFER",
            )
            with tempfile.NamedTemporaryFile(
                prefix=f".{station_id}.", suffix=".tmp.tif", dir=target_dir, delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
            try:
                with rasterio.Env(GDAL_TIFF_INTERNAL_MASK="YES"):
                    with rasterio.open(temporary_path, "w", **profile) as output:
                        output.write(raw, 1)
                        output.write_mask((~mask).astype("uint8") * 255)
                os.replace(temporary_path, target)
            finally:
                if temporary_path.exists():
                    temporary_path.unlink()

    digest = _sha256_file(target)
    metadata = {
        "dataset_id": DATASET_ID,
        "source_id": SOURCE_ID,
        "doi": DOI,
        "source_url": url,
        "license_url": "https://land.copernicus.eu/en/data-policy",
        "license_status": "CLMS_OPEN_DATA_POLICY_ATTRIBUTION_REQUIRED_CURRENT_TERMS_SNAPSHOT_REQUIRED",
        "attribution": "Copernicus Land Monitoring Service; preserve product DOI and source attribution.",
        "acquired_on": acquired_on.isoformat(),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "station_id": station_id,
        "station": station,
        "spatial_support": "20 km x 20 km nominal window centred on an ERHIN station; not a resort boundary or piste polygon",
        "data_semantics": SOURCE_SEMANTICS,
        "independent_field_ground_truth": False,
        "snow_depth_or_swe": False,
        "crs": source_crs,
        "native_resolution": source_resolution,
        "nominal_product_resolution_m": 500,
        "width": width,
        "height": height,
        "band_count": 1,
        "dtype": source_dtype,
        "nodata": source_nodata,
        "documented_scale": SCALE,
        "documented_offset": OFFSET,
        "valid_fractional_snow_cover_pixel_count": valid_count,
        "unmasked_pixel_count": total_count,
        "raw_flag_counts": flag_counts,
        "sha256": digest,
        "bytes": target.stat().st_size,
        "path": str(target),
        "ingestion_status": "DOWNLOADED_AND_VALIDATED",
    }
    sidecar_tmp = sidecar.with_suffix(".json.tmp")
    sidecar_tmp.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(sidecar_tmp, sidecar)
    return metadata


def _candidate_urls_for_date(selected_rows: list[tuple[date, list[str]]], target_date: date) -> list[str]:
    return list(dict.fromkeys(
        url
        for row_day, urls in selected_rows
        if row_day == target_date
        for url in urls
    ))


async def _ingest_station_window_candidates(
    urls: list[str], station_id: str, acquired_on: date, root: Path, station: dict,
    semaphore: asyncio.Semaphore,
) -> tuple[dict | None, list[str], list[str]]:
    error_types: list[str] = []
    error_details: list[str] = []
    for url in urls:
        try:
            async with semaphore:
                saved = await asyncio.to_thread(
                    _extract_station_window, url, station_id, acquired_on, root, station,
                )
            return saved, error_types, error_details
        except Exception as exc:
            error_types.append(type(exc).__name__)
            # Rasterio/GDAL failures are often RasterioIOError rather than
            # EnvError. Preserve their actionable message while redacting
            # credentials and signed URL query strings before persistence.
            detail = str(exc)
            detail = re.sub(
                r"(https?://[^\\s?]+)\\?[^\\s]+",
                r"\\1?[REDACTED]",
                detail,
                flags=re.IGNORECASE,
            )
            for secret_name in (
                "CLMS_S3_ACCESS_KEY_ID",
                "CLMS_S3_SECRET_ACCESS_KEY",
                "CLMS_S3_SESSION_TOKEN",
                "INGESTION_ADMIN_TOKEN",
                "AWS_ACCESS_KEY_ID",
                "AWS_SECRET_ACCESS_KEY",
                "AWS_SESSION_TOKEN",
            ):
                secret = os.getenv(secret_name, "")
                if secret:
                    detail = detail.replace(secret, "[REDACTED]")
            # Also remove common credential assignments if a library formats
            # them into an exception despite the value not being in the env.
            detail = re.sub(
                r"(?i)(authorization|x-amz-security-token|aws_secret_access_key|aws_access_key_id)(\\s*[:=]\\s*)[^\\s,;]+",
                r"\\1\\2[REDACTED]",
                detail,
            )
            if detail:
                error_details.append(detail[:1000])
    return None, error_types, error_details


async def _ingest_clms_sce_rasters() -> dict:
    if not _eodata_credentials_configured():
        return {
            "status": "AUTH_REQUIRED",
            "source_id": SOURCE_ID,
            "dataset_id": DATASET_ID,
            "required_environment_variables": [
                "CLMS_S3_ACCESS_KEY_ID",
                "CLMS_S3_SECRET_ACCESS_KEY",
            ],
            "pixel_read_status": "NOT_ATTEMPTED",
        }
    root = _storage_root()
    stations = _load_station_registry()
    timeout = httpx.Timeout(90.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        response = await client.get(CATALOGUE_URL)
        response.raise_for_status()
        if len(response.content) > MAX_CATALOGUE_BYTES:
            raise ValueError("clms_sce_catalogue_exceeds_size_limit")
        catalogue_bytes = response.content
    catalogue_sha256 = hashlib.sha256(catalogue_bytes).hexdigest()
    rows = parse_catalogue(catalogue_bytes.decode("utf-8-sig"))
    today = date.today()
    oldest = today - timedelta(days=14)
    dated_rows = []
    stale_rows = []
    for row in rows:
        day = row_date(row)
        urls = candidate_cog_urls(row)
        if day is None or not urls or day > today:
            continue
        if oldest <= day <= today:
            dated_rows.append((day, urls))
        elif today - timedelta(days=MAX_STALE_BACKFILL_DAYS) <= day < oldest:
            stale_rows.append((day, urls))
    catalogue_dates = [day for row in rows if (day := row_date(row)) is not None]
    latest_catalogue_date = max(catalogue_dates).isoformat() if catalogue_dates else None
    # Prefer fresh acquisitions. If none exist, perform a bounded historical
    # backfill so real S3 access and persistent raster storage can still be
    # exercised without mislabelling old observations as current.
    selected_rows = dated_rows if dated_rows else stale_rows
    stale_backfill = bool(selected_rows) and not bool(dated_rows)
    dates = sorted({item[0] for item in selected_rows}, reverse=True)[:MAX_DATES_PER_RUN]
    assets: list[dict] = []
    errors: list[dict] = []
    read_semaphore = asyncio.Semaphore(MAX_CONCURRENT_RASTER_READS)
    tasks = []
    for day in dates:
        # Use the selected set: stale backfill rows are deliberately
        # separate from fresh rows and must still reach the authenticated S3 reader.
        candidate_urls = _candidate_urls_for_date(selected_rows, day)
        for station_id, station in stations.items():
            tasks.append(_ingest_station_window_candidates(
                candidate_urls, station_id, day, root, station, read_semaphore,
            ))
    results = await asyncio.gather(*tasks)
    task_index = 0
    for day in dates:
        for station_id in stations:
            saved, station_errors, station_error_details = results[task_index]
            task_index += 1
            if saved is not None:
                assets.append(saved)
            else:
                candidate_urls = _candidate_urls_for_date(selected_rows, day)
                errors.append({
                    "date": day.isoformat(),
                    "station_id": station_id,
                    "attempted_cog_count": len(candidate_urls),
                    "error_types": sorted(set(station_errors)),
                    "error_details": sorted(set(station_error_details)),
                })

    fetched_at = datetime.now(timezone.utc).isoformat()
    status = _classify_ingestion_status(assets, errors, dates, stale=stale_backfill)
    payload = {
        "status": status,
        "source_id": SOURCE_ID,
        "dataset_id": DATASET_ID,
        "catalogue_url": CATALOGUE_URL,
        "catalogue_sha256": catalogue_sha256,
        "catalogue_row_count": len(rows),
        "catalogue_latest_acquisition_date": latest_catalogue_date,
        "freshness_window_days": 14,
        "stale_backfill_window_days": MAX_STALE_BACKFILL_DAYS,
        "freshness_status": "STALE_OVER_14_DAYS" if stale_backfill else ("WITHIN_14_DAYS" if dates else "NO_CANDIDATE_WITHIN_90_DAYS"),
        "catalogue_dates_found_last_14_days": len({item[0] for item in dated_rows}),
        "catalogue_dates_found_last_90_days": len({item[0] for item in dated_rows + stale_rows}),
        "authenticated_raster_read_attempted": bool(dates),
        "dates_processed": [day.isoformat() for day in dates],
        "assets_written_or_verified": len(assets),
        "errors": errors,
        "assets": assets,
        "fetched_at_utc": fetched_at,
        "station_registry_source": STATION_REGISTRY_FILENAME,
        "storage_backend": "railway_persistent_volume",
        "storage_root": str(root),
        "limitations": [
            "SCE is satellite-derived fractional snow cover at nominal 500 m, not snow depth or SWE.",
            "Windows are centred on ERHIN stations; they do not represent full resort coverage or piste polygons.",
            "This product is not independent in-situ ground truth for predictor validation.",
        ],
    }
    continuous_store.put(
        "clms_sce_raster_ingestion",
        payload,
        status=status,
        source_url=CATALOGUE_URL,
        extra={
            "dataset_id": DATASET_ID,
            "catalogue_sha256": catalogue_sha256,
            "asset_count": len(assets),
            "error_count": len(errors),
        },
    )
    return payload


# Serialize scheduler and manual runs so date/station files cannot be replaced concurrently.
_ingestion_lock = asyncio.Lock()


async def ingest_clms_sce_rasters() -> dict:
    async with _ingestion_lock:
        return await _ingest_clms_sce_rasters()


def _authorised(authorization: str | None) -> bool:
    token = os.getenv("INGESTION_ADMIN_TOKEN", "")
    return bool(token and authorization and hmac.compare_digest(authorization, f"Bearer {token}"))


@router.get("/status")
def clms_raster_status():
    mount_verified = _storage_mount_verified()
    try:
        snapshot = continuous_store.get("clms_sce_raster_ingestion", allow_last_success=True)
    except Exception as exc:
        return {
            "status": "DATABASE_UNAVAILABLE",
            "storage_persistent_configured": mount_verified,
            "storage_mount_verified": mount_verified,
            "scheduler_enabled": os.getenv("CLMS_RASTER_INGESTION_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
            "eodata_credentials_configured": _eodata_credentials_configured(),
            "error_type": type(exc).__name__,
        }
    payload = (snapshot or {}).get("payload") or (snapshot or {}).get("last_success_payload")
    current_status = (snapshot or {}).get("status")
    if not current_status:
        current_status = "AUTH_REQUIRED" if not _eodata_credentials_configured() else "NOT_RUN"
    integrity = []
    for asset in (payload or {}).get("assets", []):
        path = Path(str(asset.get("path") or ""))
        exists = path.is_file()
        actual_sha256 = _sha256_file(path) if exists else None
        integrity.append({
            "station_id": asset.get("station_id"),
            "acquired_on": asset.get("acquired_on"),
            "file_exists": exists,
            "checksum_matches": bool(exists and actual_sha256 == asset.get("sha256")),
        })
    return {
        "status": current_status,
        "storage_persistent_configured": mount_verified,
        "storage_mount_verified": mount_verified,
        "scheduler_enabled": os.getenv("CLMS_RASTER_INGESTION_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
        "eodata_credentials_configured": _eodata_credentials_configured(),
        "last_success_at": (snapshot or {}).get("last_success_at"),
        "payload": payload,
        "asset_integrity": integrity,
        "all_asset_checksums_match": bool(integrity) and all(item["checksum_matches"] for item in integrity),
        "has_last_success": bool((snapshot or {}).get("has_last_success")),
    }


@router.post("/run")
async def clms_raster_run(authorization: str | None = Header(default=None)):
    if not _authorised(authorization):
        raise HTTPException(status_code=403, detail="CLMS raster ingestion trigger is disabled or unauthorized.")
    try:
        return await ingest_clms_sce_rasters()
    except Exception as exc:
        logger.exception("clms_sce_raster_ingestion_failed")
        raise HTTPException(status_code=503, detail=f"clms_sce_raster_ingestion_failed:{type(exc).__name__}") from exc


async def _scheduler_loop() -> None:
    global _scheduler_stop
    if _scheduler_stop is not None:
        try:
            await asyncio.wait_for(_scheduler_stop.wait(), timeout=90.0)
        except asyncio.TimeoutError:
            pass
    while _scheduler_stop is not None and not _scheduler_stop.is_set():
        try:
            await ingest_clms_sce_rasters()
        except Exception:
            logger.exception("clms_sce_scheduled_ingestion_failed")
        interval = max(3600, int(os.getenv("CLMS_RASTER_INTERVAL_SECONDS", "86400")))
        try:
            await asyncio.wait_for(_scheduler_stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            pass


async def start_clms_raster_scheduler() -> None:
    global _scheduler_task, _scheduler_stop
    enabled = os.getenv("CLMS_RASTER_INGESTION_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
    persistent = _storage_mount_verified()
    credentials = _eodata_credentials_configured()
    if not enabled or not persistent or not credentials:
        logger.info(
            "clms_raster_scheduler_disabled enabled=%s persistent_storage=%s eodata_credentials=%s",
            enabled, persistent, credentials,
        )
        return
    if _scheduler_task is not None and not _scheduler_task.done():
        return
    _scheduler_stop = asyncio.Event()
    _scheduler_task = asyncio.create_task(_scheduler_loop(), name="nivo-clms-raster-ingestion")


async def stop_clms_raster_scheduler() -> None:
    global _scheduler_task, _scheduler_stop
    if _scheduler_stop is not None:
        _scheduler_stop.set()
    if _scheduler_task is not None:
        try:
            await asyncio.wait_for(_scheduler_task, timeout=5.0)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            _scheduler_task.cancel()
    _scheduler_task = None
    _scheduler_stop = None
