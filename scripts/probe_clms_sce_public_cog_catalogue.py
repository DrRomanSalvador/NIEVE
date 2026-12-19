#!/usr/bin/env python3
"""Public CLMS Europe SCE 500 m COG probe for Formigal/Panticosa station points.

Preserves native digital values and product flags. Physical percentage is
calculated only with the scale/offset documented by CLMS; this is a satellite
snow-cover product, never snow depth, SWE or independent field ground truth.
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
    "snow_cover_extent/sce_europe_500m_daily_v1/sce_europe_500m_daily_v1_cog.csv"
)
DOI = "10.2909/e2dd658f-8835-4b17-bcd5-eeb921a79a61"
TARGET_DATES = ("2025-03-25", "2026-05-06", "2026-12-15")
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


def _decode_sce_dn(value: int) -> dict:
    raw = int(value)
    if raw in FLAGS:
        return {"raw_dn": raw, "fractional_snow_cover_percent": None, "flag": FLAGS[raw]}
    if 100 <= raw <= 200:
        return {"raw_dn": raw, "fractional_snow_cover_percent": raw*SCALE+OFFSET, "flag": None}
    return {"raw_dn": raw, "fractional_snow_cover_percent": None, "flag": "UNKNOWN_RAW_CODE"}


def _sample_cog(url: str, station: dict) -> dict:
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
            if dataset.crs is None or dataset.count < 1:
                raise ValueError("clms_sce_cog_metadata_invalid")
            transformer = Transformer.from_crs("EPSG:4326", dataset.crs, always_xy=True)
            x, y = transformer.transform(float(station["lon"]), float(station["lat"]))
            row, col = dataset.index(x, y)
            if not (0 <= row < dataset.height and 0 <= col < dataset.width):
                return {"status": "POINT_OUTSIDE_RASTER", "station_id": station["id"]}
            row0, col0 = max(0, row-2), max(0, col-2)
            row1, col1 = min(dataset.height, row+3), min(dataset.width, col+3)
            window = Window(col0, row0, col1-col0, row1-row0)
            masked = dataset.read(1, window=window, masked=True)
            raw = np.asarray(masked.filled(-9999), dtype="float64")
            raw_values = [int(value) for value in raw[~np.ma.getmaskarray(masked)].ravel().tolist()]
            decoded = [_decode_sce_dn(value) for value in raw_values]
            flag_counts = {}
            for item in decoded:
                if item["flag"] and item["flag"] != "UNKNOWN_RAW_CODE":
                    flag_counts[item["flag"]] = flag_counts.get(item["flag"], 0) + 1
            unknown_raw_counts = sum(item["flag"] == "UNKNOWN_RAW_CODE" for item in decoded)
            valid_raw = [item["raw_dn"] for item in decoded if item["fractional_snow_cover_percent"] is not None]
            physical = [item["fractional_snow_cover_percent"] for item in decoded if item["fractional_snow_cover_percent"] is not None]
            total_window_pixels = int(window.width * window.height)
            masked_pixel_count = total_window_pixels - len(raw_values)
            center_value = None
            if not np.ma.is_masked(masked[row-row0, col-col0]):
                center_value = int(masked[row-row0, col-col0])
            return {
                "status": "PIXEL_WINDOW_READ" if raw_values else "PIXEL_WINDOW_MASKED",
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
                    "dtypes": list(dataset.dtypes),
                    "nodata": dataset.nodata,
                    "resolution": list(dataset.res),
                    "window_shape": {"width": int(window.width), "height": int(window.height)},
                },
                "pixel_window": {
                    "row": row,
                    "column": col,
                    "center_raw_dn": center_value,
                    "raw_dn_values": raw_values,
                    "raw_flag_counts": flag_counts,
                    "unknown_raw_code_count": unknown_raw_counts,
                    "valid_dn_count": len(valid_raw),
                    "total_window_pixels": total_window_pixels,
                    "masked_pixel_count": masked_pixel_count,
                    "valid_fraction_of_window": len(valid_raw)/total_window_pixels if total_window_pixels else 0.0,
                    "valid_fraction_of_nonmasked_pixels": len(valid_raw)/len(raw_values) if raw_values else 0.0,
                    "documented_scale": SCALE,
                    "documented_offset": OFFSET,
                    "fractional_snow_cover_percent_values": physical,
                    "fractional_snow_cover_percent_mean": float(np.mean(physical)) if physical else None,
                    "fractional_snow_cover_percent_median": float(np.median(physical)) if physical else None,
                    "interpretation": "CLMS SCE500 physical percent using official scale/offset; flags retained separately; 5x5 neighbourhood, not a piste polygon.",
                },
            }


def main() -> int:
    import requests  # Installed by scripts/requirements-phase5.txt; keep backend tests dependency-free.

    output_dir = Path("data/cdse/sce")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = Path("data/cdse/sce_public_cog_probe.json")
    report = {
        "status": "UNAVAILABLE",
        "source": "Copernicus Land Monitoring Service Snow Cover Extent Europe 500 m daily v1",
        "catalogue_url": CATALOGUE_URL,
        "doi": DOI,
        "data_class": "SATELLITE_DERIVED_FRACTIONAL_SNOW_COVER",
        "independent_field_ground_truth": False,
        "eligible_as_predictor_validation_target": False,
        "requested_dates": list(TARGET_DATES),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": [],
    }
    try:
        response = requests.get(CATALOGUE_URL, timeout=90)
        response.raise_for_status()
        report["catalogue_http_status"] = response.status_code
        report["catalogue_sha256"] = hashlib.sha256(response.content).hexdigest()
        csv_text = response.content.decode("utf-8-sig")
        try:
            dialect = csv.Sniffer().sniff(csv_text[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO(csv_text), dialect=dialect)
        report["catalogue_columns"] = reader.fieldnames or []
        rows = list(reader)
        report["catalogue_row_count"] = len(rows)
        report["catalogue_snapshot_path"] = str(output_dir / "sce_europe_500m_daily_v1_cog_catalogue.csv")
        (output_dir / "sce_europe_500m_daily_v1_cog_catalogue.csv").write_bytes(response.content)
        report["status"] = "PUBLIC_CATALOGUE_AVAILABLE"
        station_data = json.loads(Path("data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
        stations = [item for item in station_data["stations"] if item["id"] in {"N002", "N004"}]
        for day in TARGET_DATES:
            matching_rows = [row for row in rows if _row_has_date(row, day)]
            day_result = {"date": day, "catalogue_match_count": len(matching_rows), "samples": []}
            for row in matching_rows[:1]:
                urls = _candidate_urls(row)
                day_result.setdefault("catalogue_rows", []).append(row)
                for url in urls[:1]:
                    for station in stations:
                        sample = {"url": url}
                        try:
                            sample.update(_sample_cog(url, station))
                        except Exception as exc:
                            sample.update({"status": "COG_READ_FAILED", "station_id": station["id"], "error_type": type(exc).__name__, "detail": str(exc)[:300]})
                        day_result["samples"].append(sample)
            report["results"].append(day_result)
        report["raw_pixel_window_count"] = sum(
            item.get("status") == "PIXEL_WINDOW_READ"
            for day in report["results"] for item in day["samples"]
        )
        report["status"] = "PUBLIC_COG_WINDOWS_READ" if report["raw_pixel_window_count"] else "PUBLIC_CATALOGUE_AVAILABLE_NO_PIXEL_READ"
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
        "raw_pixel_window_count": report.get("raw_pixel_window_count", 0),
        "results": report["results"],
        "output": str(output_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
