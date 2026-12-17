#!/usr/bin/env python3
"""Live, non-persistent probe of the CLMS SCE COG acquisition path.

This probe reads one recent catalogue date around the two ERHIN reference
stations into a temporary directory. It does not configure or claim Railway
persistence and does not treat SCE as snow depth, SWE, or piste-level truth.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app import clms_raster_ingestion as clms  # noqa: E402


async def run_probe() -> dict:
    timeout = httpx.Timeout(90.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        response = await client.get(clms.CATALOGUE_URL)
        response.raise_for_status()
        catalogue_bytes = response.content
    if len(catalogue_bytes) > clms.MAX_CATALOGUE_BYTES:
        raise RuntimeError("live_catalogue_exceeds_size_limit")

    catalogue_sha256 = hashlib.sha256(catalogue_bytes).hexdigest()
    rows = clms.parse_catalogue(catalogue_bytes.decode("utf-8-sig"))
    today = datetime.now(timezone.utc).date()
    oldest = today - timedelta(days=14)
    stations = clms._load_station_registry()
    dated_rows = []
    all_candidates = []
    for row in rows:
        acquired_on = clms.row_date(row)
        urls = clms.candidate_cog_urls(row)
        if acquired_on is not None and urls:
            all_candidates.append((acquired_on, urls))
        if acquired_on is not None and oldest <= acquired_on <= today and urls:
            dated_rows.append((acquired_on, urls))
    dates = sorted({item[0] for item in dated_rows}, reverse=True)
    if not dates:
        latest_available = max((item[0] for item in all_candidates), default=None)
        latest_urls = list(dict.fromkeys(
            url for day, candidates in all_candidates if day == latest_available
            for url in candidates
        ))
        return {
            "probe_status": "CATALOGUE_AVAILABLE_NO_RECENT_COG",
            "persistence_status": "NOT_TESTED_TEMPORARY_DIRECTORY_ONLY",
            "catalogue_url": clms.CATALOGUE_URL,
            "catalogue_sha256": catalogue_sha256,
            "catalogue_row_count": len(rows),
            "catalogue_columns": list(rows[0].keys())[:50],
            "lookback_days": 14,
            "latest_catalogue_cog_date": latest_available.isoformat() if latest_available else None,
            "latest_candidate_cog_count": len(latest_urls),
            "latest_candidate_cog_sample": latest_urls[:3],
            "sample_catalogue_rows": rows[:2] if not all_candidates else [],
            "scientific_limitations": [
                "No COG candidate with a parsed acquisition date was found in the last 14 days.",
                "No raster pixels were downloaded or interpreted by this probe.",
                "SCE is not snow depth or SWE and is not piste-level ground truth.",
            ],
        }

    acquired_on = dates[0]
    urls = list(dict.fromkeys(
        url for day, candidates in dated_rows if day == acquired_on for url in candidates
    ))
    results = []
    errors = []
    stations = clms._load_station_registry()
    with tempfile.TemporaryDirectory(prefix="clms-sce-live-probe-") as directory:
        root = Path(directory)
        for station_id, station in stations.items():
            saved = None
            for url in urls:
                try:
                    saved = await asyncio.to_thread(
                        clms._extract_station_window, url, station_id, acquired_on, root, station
                    )
                    break
                except Exception as exc:  # provider assets can have different footprints
                    errors.append({
                        "station_id": station_id,
                        "url": url,
                        "error_type": type(exc).__name__,
                    })
            if saved is None:
                raise RuntimeError(f"no_usable_clms_sce_cog_for_station_{station_id}")
            raster_path = Path(saved["path"])
            sidecar_path = raster_path.with_suffix(".json")
            if not raster_path.is_file() or not sidecar_path.is_file():
                raise RuntimeError(f"clms_sce_probe_output_missing_for_{station_id}")
            actual_sha = clms._sha256_file(raster_path)
            if actual_sha != saved["sha256"]:
                raise RuntimeError(f"clms_sce_probe_checksum_mismatch_for_{station_id}")
            with rasterio.open(raster_path) as dataset:
                if dataset.count != 1 or dataset.crs is None:
                    raise RuntimeError(f"clms_sce_probe_geotiff_structure_invalid_for_{station_id}")
                if dataset.width != saved["width"] or dataset.height != saved["height"]:
                    raise RuntimeError(f"clms_sce_probe_geotiff_dimensions_mismatch_for_{station_id}")
                if dataset.read_masks(1).size != dataset.width * dataset.height:
                    raise RuntimeError(f"clms_sce_probe_geotiff_mask_invalid_for_{station_id}")
            with sidecar_path.open(encoding="utf-8") as sidecar_file:
                sidecar = json.load(sidecar_file)
            if sidecar.get("sha256") != actual_sha:
                raise RuntimeError(f"clms_sce_probe_sidecar_mismatch_for_{station_id}")
            results.append({
                "station_id": station_id,
                "station": station,
                "acquired_on": saved["acquired_on"],
                "source_url": saved["source_url"],
                "crs": saved["crs"],
                "native_resolution": saved["native_resolution"],
                "width": saved["width"],
                "height": saved["height"],
                "unmasked_pixel_count": saved["unmasked_pixel_count"],
                "valid_fractional_snow_cover_pixel_count": saved["valid_fractional_snow_cover_pixel_count"],
                "raw_flag_counts": saved["raw_flag_counts"],
                "sha256": actual_sha,
                "bytes": saved["bytes"],
            })

    return {
        "probe_status": "LIVE_COG_READ_AND_TEMPORARY_CHECKSUM_VERIFIED",
        "persistence_status": "NOT_TESTED_TEMPORARY_DIRECTORY_ONLY",
        "catalogue_url": clms.CATALOGUE_URL,
        "catalogue_sha256": catalogue_sha256,
        "catalogue_rows": len(rows),
        "acquired_on": acquired_on.isoformat(),
        "candidate_cog_count": len(urls),
        "station_windows": results,
        "rejected_asset_attempts": errors,
        "scientific_limitations": [
            "SCE is satellite-derived fractional snow cover, not snow depth or SWE.",
            "The windows are centred on ERHIN stations, not resort boundaries or piste polygons.",
            "This probe does not establish independent in-situ ground truth or production persistence.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_probe()), ensure_ascii=False, indent=2))
