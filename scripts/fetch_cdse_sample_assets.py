#!/usr/bin/env python3
"""Optional authenticated download of small representative CDSE COG assets."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

API = "https://stac.dataspace.copernicus.eu/v1"
TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
LON, LAT = -0.36, 42.77
ASSETS = {"sentinel-1-grd": "vv", "sentinel-2-l2a": "B03_10m"}


def main() -> int:
    missing = [key for key in ("CDSE_USERNAME", "CDSE_PASSWORD") if not os.getenv(key)]
    if missing:
        print("NOT_CONFIGURED: missing " + ", ".join(missing))
        return 0
    session = requests.Session()
    token_response = session.post(TOKEN_URL, data={
        "client_id": "cdse-public",
        "grant_type": "password",
        "username": os.environ["CDSE_USERNAME"],
        "password": os.environ["CDSE_PASSWORD"],
    }, timeout=45)
    token_response.raise_for_status()
    token = token_response.json()["access_token"]
    session.headers["Authorization"] = f"Bearer {token}"
    now = datetime.now(timezone.utc)
    search_base = {
        "bbox": [LON - 0.01, LAT - 0.01, LON + 0.01, LAT + 0.01],
        "datetime": f"{(now - timedelta(days=60)).date().isoformat()}T00:00:00Z/{now.date().isoformat()}T23:59:59Z",
        "limit": 20,
    }
    outdir = Path("data/cdse")
    outdir.mkdir(parents=True, exist_ok=True)
    results = {"downloaded_at": now.isoformat(), "reference_point": [LAT, LON], "assets": [], "status": "NO_INTEGRADA"}
    for collection, asset_key in ASSETS.items():
        response = session.post(f"{API}/search", json={**search_base, "collections": [collection]}, timeout=90)
        response.raise_for_status()
        features = response.json().get("features", [])
        candidates = sorted(features, key=lambda x: x.get("properties", {}).get("datetime", ""), reverse=True)
        def bbox_covers_reference(item):
            bbox = item.get("bbox")
            return bool(bbox and bbox[0] <= LON <= bbox[2] and bbox[1] <= LAT <= bbox[3])
        selected = next((item for item in candidates
                         if asset_key in (item.get("assets") or {}) and bbox_covers_reference(item)), None)
        if selected is None:
            results["assets"].append({"collection": collection, "status": "ASSET_NOT_FOUND", "asset_key": asset_key})
            continue
        asset = selected["assets"][asset_key]
        href = asset.get("href")
        if not href:
            results["assets"].append({"collection": collection, "status": "ASSET_HREF_MISSING", "asset_key": asset_key})
            continue
        safe_id = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in selected["id"])
        target = outdir / f"{safe_id}_{asset_key}.tif"
        download = session.get(href, stream=True, timeout=(30, 180))
        download.raise_for_status()
        digest = hashlib.sha256()
        size = 0
        with target.open("wb") as handle:
            for chunk in download.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        results["assets"].append({
            "collection": collection,
            "item_id": selected["id"],
            "datetime": selected.get("properties", {}).get("datetime"),
            "bbox": selected.get("bbox"),
            "asset_key": asset_key,
            "path": str(target),
            "bytes": size,
            "sha256": digest.hexdigest(),
            "status": "DOWNLOADED_CANDIDATE_NOT_INTEGRATED",
        })
    summary = outdir / "download_summary.json"
    summary.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    manifest_path = Path("data/MANIFEST.yaml")
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    for dataset_id, collection in (("sentinel1_grd", "sentinel-1-grd"), ("sentinel2_l2a", "sentinel-2-l2a")):
        dataset = next((item for item in manifest["datasets"] if item["dataset_id"] == dataset_id), None)
        if dataset is not None:
            dataset["candidate_downloads"] = [
                item for item in results["assets"] if item.get("collection") == collection
            ]
            dataset["status"] = "NO_INTEGRADA"
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print("NO_INTEGRADA: inspect GeoTIFF CRS, raster bounds, nodata, calibration and quality masks before pixel processing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
