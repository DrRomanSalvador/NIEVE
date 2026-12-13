#!/usr/bin/env python3
"""Optional authenticated CDSE sample download using collection IDs from /collections."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API = "https://stac.dataspace.copernicus.eu/v1"
TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
LON, LAT = -0.36, 42.77
RETRY = Retry(
    total=6, connect=6, read=6, status=6, backoff_factor=1.0,
    backoff_jitter=0.5, status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset({"GET", "POST"}),
    respect_retry_after_header=True, raise_on_status=False,
)


def session_with_retry():
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=RETRY))
    session.headers.update({"User-Agent": "NivoFusion-Pyrenees/0.6.1 public-data-discovery"})
    return session


def collection_pages(session):
    response = session.get(f"{API}/collections", timeout=60)
    all_items = []
    for _ in range(100):
        response.raise_for_status()
        document = response.json()
        all_items.extend(document.get("collections") or [])
        link = next((x for x in document.get("links", []) if x.get("rel") == "next"), None)
        if not link:
            return all_items
        url = link.get("href")
        if not url or urlparse(url).netloc != urlparse(API).netloc:
            raise RuntimeError("STAC collection pagination left the CDSE catalogue host")
        response = session.request((link.get("method") or "GET").upper(), url, json=link.get("body"), timeout=60)
    raise RuntimeError("STAC collection pagination exceeded 100 pages")


def main() -> int:
    missing = [key for key in ("CDSE_USERNAME", "CDSE_PASSWORD") if not os.getenv(key)]
    if missing:
        print("NOT_CONFIGURED: missing " + ", ".join(missing))
        return 0
    session = session_with_retry()
    collections = collection_pages(session)
    candidates = {}
    for item in collections:
        identity = f"{item.get('id', '')} {item.get('title', '')}".lower()
        if "sentinel-1" in identity or "sentinel 1" in identity:
            candidates["sentinel1_grd"] = item.get("id")
        if "sentinel-2" in identity or "sentinel 2" in identity:
            candidates["sentinel2_l2a"] = item.get("id")
    if not candidates:
        print("NO_INTEGRADA: /collections did not list Sentinel-1 or Sentinel-2 collections")
        return 0

    token_response = session.post(TOKEN_URL, data={
        "client_id": "cdse-public", "grant_type": "password",
        "username": os.environ["CDSE_USERNAME"], "password": os.environ["CDSE_PASSWORD"],
    }, timeout=45)
    token_response.raise_for_status()
    session.headers["Authorization"] = f"Bearer {token_response.json()['access_token']}"
    now = datetime.now(timezone.utc)
    search_base = {
        "bbox": [LON - 0.01, LAT - 0.01, LON + 0.01, LAT + 0.01],
        "datetime": f"{(now - timedelta(days=60)).date().isoformat()}T00:00:00Z/{now.date().isoformat()}T23:59:59Z",
        "limit": 20,
    }
    outdir = Path("data/cdse")
    outdir.mkdir(parents=True, exist_ok=True)
    results = {
        "downloaded_at": now.isoformat(), "reference_point": [LAT, LON],
        "listed_collection_ids": candidates, "assets": [], "status": "NO_INTEGRADA",
    }
    for dataset_id, collection in candidates.items():
        response = session.post(f"{API}/search", json={**search_base, "collections": [collection]}, timeout=90)
        response.raise_for_status()
        features = response.json().get("features", [])
        candidates_for_download = sorted(
            features, key=lambda x: x.get("properties", {}).get("datetime", ""), reverse=True
        )
        asset_key = "vv" if dataset_id == "sentinel1_grd" else "B03_10m"
        selected = next((
            item for item in candidates_for_download
            if asset_key in (item.get("assets") or {})
            and item.get("bbox") is not None
            and item["bbox"][0] <= LON <= item["bbox"][2]
            and item["bbox"][1] <= LAT <= item["bbox"][3]
        ), None)
        if selected is None:
            results["assets"].append({
                "dataset_id": dataset_id, "collection": collection,
                "status": "ASSET_NOT_FOUND", "asset_key": asset_key,
            })
            continue
        href = selected["assets"][asset_key].get("href")
        if not href:
            results["assets"].append({"dataset_id": dataset_id, "status": "ASSET_HREF_MISSING"})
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
            "dataset_id": dataset_id, "collection": collection, "item_id": selected["id"],
            "datetime": selected.get("properties", {}).get("datetime"), "bbox": selected.get("bbox"),
            "asset_key": asset_key, "path": str(target), "bytes": size,
            "sha256": digest.hexdigest(), "status": "DESCARGADA",
        })
    (outdir / "download_summary.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest_path = Path("data/MANIFEST.yaml")
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    for dataset_id in ("sentinel1_grd", "sentinel2_l2a"):
        dataset = next((item for item in manifest["datasets"] if item["dataset_id"] == dataset_id), None)
        if dataset is not None:
            dataset["candidate_downloads"] = [item for item in results["assets"] if item.get("dataset_id") == dataset_id]
            # Download + checksum alone do not verify CRS, raster coverage, nodata or scientific suitability.
            dataset["status"] = "NO_INTEGRADA"
            dataset["reason"] = "Asset downloaded as candidate; CRS, pixel coverage, nodata and processing remain unverified."
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print("NO_INTEGRADA: inspect GeoTIFF CRS, raster bounds, nodata, calibration and quality masks before pixel processing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
