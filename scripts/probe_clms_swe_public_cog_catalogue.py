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
    "The public CSV catalogue exposes metadata and object paths, not proof of usable pixels. "
    "CLMS documentation describes Sentinel Hub BYOC Process API access (OAuth). "
    "This probe does not request pixels at Formigal or Panticosa because the official "
    "product specification excludes mountainous regions."
)
DOMAIN_ELIGIBILITY = {
    "eligible_for_formigal_panticosa": False,
    "reason": "The CLMS SWE-NH-5km product explicitly excludes mountainous regions.",
    "algorithm_dependency": "The product assimilates synoptic in-situ snow-depth observations; it is not independent field ground truth.",
}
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
        "domain_eligibility": DOMAIN_ELIGIBILITY,
        "pixel_sampling": "NOT_ATTEMPTED_PRODUCT_EXCLUDES_MOUNTAINOUS_REGIONS",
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
        for day in TARGET_DATES:
            matching_rows = [row for row in rows if _row_has_date(row, day)]
            day_result = {
                "date": day,
                "catalogue_match_count": len(matching_rows),
                "s3_object_paths": [
                    str(row["s3_path"]) for row in matching_rows if row.get("s3_path")
                ],
                "pixel_sampling_status": "NOT_ATTEMPTED_PRODUCT_EXCLUDES_MOUNTAINOUS_REGIONS",
            }
            if matching_rows:
                day_result["catalogue_rows"] = matching_rows[:1]
            report["results"].append(day_result)
        report["raw_pixel_read_count"] = 0
        report["status"] = "PUBLIC_CATALOGUE_AVAILABLE_DOMAIN_NOT_ELIGIBLE_FOR_MOUNTAIN_RESORTS"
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
        "eligible_for_formigal_panticosa": DOMAIN_ELIGIBILITY["eligible_for_formigal_panticosa"],
        "results": report["results"],
        "output": str(output_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
