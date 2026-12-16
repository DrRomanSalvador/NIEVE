#!/usr/bin/env python3
"""Public CLMS SWE v2 COG catalogue probe; no CDSE credentials required.

The raster is a 5 km satellite-derived SWE product, not an in-situ observation
or independent ground-truth target. Native values and flags are preserved.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin


CATALOGUE_URL = (
    "https://s3.waw3-1.cloudferro.com/swift/v1/CatalogueCSV/bio-geophysical/"
    "snow_water_equivalent/swe_northernhemisphere_5km_daily_v2/"
    "swe_northernhemisphere_5km_daily_v2_cog.csv"
)
DOI = "10.2909/9029c361-18b7-4189-bff9-744a2821858d"
ACCESS_NOTE = (
    "The CSV catalogue is public metadata and does not prove pixel access. "
    "Official CLMS documentation exposes raster access through the Sentinel Hub "
    "BYOC Process API (OAuth); CDSE S3 access is a separate authenticated route. "
    "This probe only inspects catalogue metadata and does not download raster pixels."
)
TARGET_DATES = ("2025-03-25", "2026-05-06", "2026-12-15")


def _parse_catalogue(csv_text: str) -> tuple[str, list[str], list[dict]]:
    """Parse the published catalogue using its actual header delimiter.

    SWE v2 catalogue snapshots are semicolon-delimited. csv.Sniffer may
    incorrectly select comma because metadata fields contain punctuation,
    silently collapsing each row into one dictionary key.
    """
    header = next((line for line in csv_text.splitlines() if line.strip()), "")
    counts = {delimiter: header.count(delimiter) for delimiter in (";", ",", "\t")}
    delimiter = max(counts, key=counts.get)
    if counts[delimiter] == 0:
        delimiter = ","
    reader = csv.DictReader(io.StringIO(csv_text), delimiter=delimiter)
    return delimiter, reader.fieldnames or [], list(reader)


def _row_has_date(row: dict, day: str) -> bool:
    tokens = (day, day.replace("-", ""), day.replace("-", "_"))
    return any(token in str(value or "") for value in row.values() for token in tokens)


def _candidate_urls(row: dict) -> list[str]:
    urls = []
    for value in row.values():
        raw = str(value or "").strip()
        if not raw:
            continue
        lower = raw.lower().split("?", 1)[0]
        if lower.endswith((".tif", ".tiff")):
            urls.append(raw if raw.startswith("https://") else urljoin(CATALOGUE_URL, raw))
    return list(dict.fromkeys(urls))


def _sample_cog(url: str, station: dict) -> dict:
    import math
    import numpy as np
    import rasterio
    from rasterio.windows import Window
    from pyproj import Transformer

    with rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        GDAL_HTTP_MULTIRANGE="YES",
        GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
    ):
        with rasterio.open("/vsicurl/" + url) as dataset:
            if dataset.crs is None:
                raise ValueError("clms_swe_cog_crs_missing")
            transformer = Transformer.from_crs("EPSG:4326", dataset.crs, always_xy=True)
            x, y = transformer.transform(float(station["lon"]), float(station["lat"]))
            row, col = dataset.index(x, y)
            if not (0 <= row < dataset.height and 0 <= col < dataset.width):
                return {"status": "POINT_OUTSIDE_RASTER", "station_id": station["id"]}
            window = Window(col, row, 1, 1)
            raw = dataset.read(1, window=window, masked=True)
            value = float(raw[0, 0]) if not np.ma.is_masked(raw[0, 0]) else None
            variance = None
            variance_masked = None
            if dataset.count >= 2:
                variance_masked = dataset.read(2, window=window, masked=True)
                variance = (
                    float(variance_masked[0, 0])
                    if not np.ma.is_masked(variance_masked[0, 0]) else None
                )
            center_x, center_y = rasterio.transform.xy(dataset.transform, row, col, offset="center")
            inverse = Transformer.from_crs(dataset.crs, "EPSG:4326", always_xy=True)
            center_lon, center_lat = inverse.transform(center_x, center_y)
            pixel_distance_m = _haversine_m(float(station["lat"]), float(station["lon"]), center_lat, center_lon)
            return {
                "status": "PIXEL_READ_RAW_VALUE" if value is not None else "PIXEL_MASKED_OR_NODATA",
                "station_id": station["id"],
                "station_name": station["name"],
                "station_coordinates": {"latitude": station["lat"], "longitude": station["lon"], "elevation_m": station["elevation_m"]},
                "raster": {
                    "crs": str(dataset.crs),
                    "width": dataset.width,
                    "height": dataset.height,
                    "band_count": dataset.count,
                    "band_descriptions": list(dataset.descriptions),
                    "band1_tags": dataset.tags(1),
                    "band2_tags": dataset.tags(2) if dataset.count >= 2 else {},
                    "dtypes": list(dataset.dtypes),
                    "nodata": dataset.nodata,
                    "resolution": list(dataset.res),
                },
                "pixel": {
                    "row": row,
                    "column": col,
                    "center_longitude": center_lon,
                    "center_latitude": center_lat,
                    "station_to_pixel_center_distance_m": round(pixel_distance_m, 1),
                    "raw_swe_band1_value": value,
                    "raw_variance_band2_value": variance,
                    "raw_negative_value_flag": value is not None and value < 0,
                    "interpretation": "Native raster values only; no flag remapping, unit conversion, interpolation or inference.",
                },
            }


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    import math
    radius = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2-lat1), math.radians(lon2-lon1)
    value = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2*radius*math.atan2(math.sqrt(value), math.sqrt(1-value))


def main() -> int:
    import requests  # Installed by scripts/requirements-phase5.txt; keep backend tests dependency-free.

    output_dir = Path("data/cdse/swe")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = Path("data/cdse/swe_public_cog_probe.json")
    report = {
        "status": "UNAVAILABLE",
        "source": "Copernicus Land Monitoring Service SWE Northern Hemisphere v2",
        "catalogue_url": CATALOGUE_URL,
        "doi": DOI,
        "data_class": "SATELLITE_DERIVED_SWE_GRID",
        "independent_field_ground_truth": False,
        "eligible_as_predictor_validation_target": False,
        "requested_dates": list(TARGET_DATES),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": [],
        "access_note": ACCESS_NOTE,
    }
    try:
        response = requests.get(CATALOGUE_URL, timeout=90)
        response.raise_for_status()
        report["catalogue_http_status"] = response.status_code
        report["catalogue_sha256"] = hashlib.sha256(response.content).hexdigest()
        csv_text = response.content.decode("utf-8-sig")
        delimiter, fieldnames, rows = _parse_catalogue(csv_text)
        report["catalogue_delimiter"] = delimiter
        report["catalogue_columns"] = fieldnames
        report["catalogue_row_count"] = len(rows)
        report["catalogue_snapshot_path"] = str(output_dir / "swe_nh_5km_daily_v2_cog_catalogue.csv")
        (output_dir / "swe_nh_5km_daily_v2_cog_catalogue.csv").write_bytes(response.content)
        report["status"] = "PUBLIC_CATALOGUE_AVAILABLE"
        station_data = json.loads(Path("data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
        stations = [item for item in station_data["stations"] if item["id"] in {"N002", "N004"}]
        for day in TARGET_DATES:
            matching_rows = [row for row in rows if _row_has_date(row, day)]
            day_result = {"date": day, "catalogue_match_count": len(matching_rows), "samples": []}
            day_result["s3_object_paths"] = [
                str(row["s3_path"]) for row in matching_rows if row.get("s3_path")
            ]
            if day_result["s3_object_paths"]:
                day_result["cog_access_status"] = (
                    "CATALOGUE_METADATA_ONLY_AUTHENTICATED_CDSE_S3_DOWNLOAD_REQUIRED"
                )
            for row in matching_rows[:1]:
                urls = _candidate_urls(row)
                day_result.setdefault("catalogue_rows", []).append(row)
                for url in urls[:1]:
                    for station in stations:
                        sample = {"url": url, "url_sha256": hashlib.sha256(url.encode()).hexdigest()}
                        try:
                            sample.update(_sample_cog(url, station))
                        except Exception as exc:
                            sample.update({"status": "COG_READ_FAILED", "station_id": station["id"], "error_type": type(exc).__name__, "detail": str(exc)[:300]})
                        day_result["samples"].append(sample)
            report["results"].append(day_result)
        total_pixels = sum(item.get("status") == "PIXEL_READ_RAW_VALUE" for day in report["results"] for item in day["samples"])
        report["raw_pixel_read_count"] = total_pixels
        report["status"] = "PUBLIC_COG_SAMPLES_READ" if total_pixels else "PUBLIC_CATALOGUE_AVAILABLE_NO_PIXEL_READ"
    except requests.RequestException as exc:
        report["status"] = "CATALOGUE_REQUEST_FAILED"
        report["error_type"] = type(exc).__name__
        if getattr(exc, "response", None) is not None:
            report["response_excerpt"] = exc.response.text[:500]
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        report["status"] = "CATALOGUE_PARSE_FAILED"
        report["error_type"] = type(exc).__name__
        report["detail"] = str(exc)[:500]
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "catalogue_row_count": report.get("catalogue_row_count"),
        "catalogue_columns": report.get("catalogue_columns"),
        "sampled_pixel_count": report.get("raw_pixel_read_count", 0),
        "results": report["results"],
        "output": str(output_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
