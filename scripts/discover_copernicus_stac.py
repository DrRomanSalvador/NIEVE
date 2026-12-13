#!/usr/bin/env python3
"""Discover current CDSE STAC candidates around the reference point; discovery is not ingestion."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
API = "https://stac.dataspace.copernicus.eu/v1"
LON, LAT = -0.36, 42.77
BBOX = [LON - 0.01, LAT - 0.01, LON + 0.01, LAT + 0.01]
COLLECTIONS = ["sentinel-1-grd", "sentinel-2-l2a"]


def main() -> int:
    now = datetime.now(timezone.utc)
    payload = {
        "bbox": BBOX,
        "datetime": f"{(now - timedelta(days=365)).date().isoformat()}T00:00:00Z/{now.date().isoformat()}T23:59:59Z",
        "limit": 100,
    }
    results = {
        "queried_at": now.isoformat(),
        "endpoint": API,
        "reference_point": {"longitude": LON, "latitude": LAT},
        "bbox": BBOX,
        "catalog_collections": {},
        "items": {},
        "ingestion_status": "NO_INTEGRADA",
        "note": "Catalog discovery only. No raster assets downloaded, checksum verified, CRS inspected or pixel masks processed.",
    }
    session = requests.Session()
    retry = Retry(total=5, connect=5, read=5, status=5, backoff_factor=2,
                  status_forcelist=(429, 500, 502, 503, 504), allowed_methods=frozenset({"GET", "POST"}))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"User-Agent": "NivoFusion-Pyrenees-Phase5/0.1"})
    collection_listing = session.get(f"{API}/collections", timeout=45)
    collection_listing.raise_for_status()
    listed = {c["id"] for c in collection_listing.json().get("collections", [])}
    collection_documents = {}
    for collection in COLLECTIONS:
        direct = session.get(f"{API}/collections/{collection}", timeout=45)
        exists = direct.status_code == 200
        results["catalog_collections"][collection] = {
            "listed_on_first_page": collection in listed,
            "direct_endpoint_http": direct.status_code,
            "available": exists,
        }
        if not exists:
            results["items"][collection] = {"status": "COLLECTION_NOT_AVAILABLE", "features": []}
            continue
        collection_documents[collection] = direct.json()
        response = session.post(
            f"{API}/search",
            json={**payload, "collections": [collection]},
            timeout=90,
        )
        response.raise_for_status()
        features = response.json().get("features", [])
        results["items"][collection] = {
            "status": "CATALOG_ITEMS_FOUND" if features else "NO_ITEMS_IN_QUERY_WINDOW",
            "features": [{
                "id": item.get("id"),
                "datetime": item.get("properties", {}).get("datetime"),
                "bbox": item.get("bbox"),
                "cloud_cover": item.get("properties", {}).get("eo:cloud_cover"),
                "bbox_contains_reference_point": (
                    item.get("bbox") is not None
                    and item["bbox"][0] <= LON <= item["bbox"][2]
                    and item["bbox"][1] <= LAT <= item["bbox"][3]
                ),
                "assets": sorted((item.get("assets") or {}).keys()),
            } for item in features],
        }
    all_collections = collection_listing.json().get("collections", [])
    snow_collections = [
        {"id": c["id"], "title": c.get("title")}
        for c in all_collections
        if any(term in (c.get("id", "") + " " + c.get("title", "")).lower()
               for term in ("snow", "hrsi", "high resolution snow"))
    ]
    dem_collections = [
        {"id": c["id"], "title": c.get("title")}
        for c in all_collections
        if "cop-dem" in (c.get("id", "") + " " + c.get("title", "")).lower()
    ]
    results["catalog_collections"]["snow_related_candidates"] = snow_collections
    results["catalog_collections"]["copernicus_dem_candidates"] = dem_collections
    out = ROOT / "data" / "copernicus_stac_discovery.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
