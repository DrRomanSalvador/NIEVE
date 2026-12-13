#!/usr/bin/env python3
"""Discover current CDSE STAC collections and items; discovery is not ingestion."""
from __future__ import annotations

import json
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
API = "https://stac.dataspace.copernicus.eu/v1"
LON, LAT = -0.36, 42.77
BBOX = [LON - 0.01, LAT - 0.01, LON + 0.01, LAT + 0.01]
RETRY = Retry(
    total=6, connect=6, read=6, status=6, backoff_factor=1.0,
    backoff_jitter=0.5, status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset({"GET", "POST"}),
    respect_retry_after_header=True, raise_on_status=False,
)


def build_session():
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=RETRY))
    session.headers.update({"User-Agent": "NivoFusion-Pyrenees/0.6.1 public-data-discovery"})
    return session


def same_host(url):
    return urlparse(url).netloc == urlparse(API).netloc


def collect_pages(session, first_response, method="GET", body=None, max_pages=100):
    response = first_response
    pages, items = [], []
    for _ in range(max_pages):
        response.raise_for_status()
        document = response.json()
        pages.append({"url": response.url, "http_status": response.status_code})
        if "collections" in document:
            items.extend(document.get("collections") or [])
        else:
            items.extend(document.get("features") or [])
        next_link = next((link for link in document.get("links", []) if link.get("rel") == "next"), None)
        if not next_link:
            return pages, items
        url = urljoin(API, next_link.get("href", ""))
        if not next_link.get("href") or not same_host(url):
            raise RuntimeError("STAC next link leaves the configured catalogue host")
        next_method = (next_link.get("method") or "GET").upper()
        next_body = next_link.get("body")
        response = session.request(next_method, url, json=next_body, timeout=90)
    raise RuntimeError(f"STAC pagination exceeded {max_pages} pages")


def main() -> int:
    now = datetime.now(timezone.utc)
    payload = {
        "bbox": BBOX,
        "datetime": f"{(now - timedelta(days=365)).date().isoformat()}T00:00:00Z/{now.date().isoformat()}T23:59:59Z",
        "limit": 100,
    }
    results = {
        "queried_at": now.isoformat(), "endpoint": API,
        "reference_point": {"longitude": LON, "latitude": LAT}, "bbox": BBOX,
        "catalog_collections": {"pages": [], "all_ids": [], "sentinel_candidates": []},
        "items": {}, "ingestion_status": "NO_INTEGRADA",
        "note": "Catalog metadata only. No raster assets downloaded, checksum verified, CRS inspected or pixel masks processed.",
    }
    session = build_session()
    collections_response = session.get(f"{API}/collections", timeout=60)
    collection_pages, collections = collect_pages(session, collections_response)
    ids = {item.get("id") for item in collections if item.get("id")}
    results["catalog_collections"]["pages"] = collection_pages
    results["catalog_collections"]["all_ids"] = sorted(ids)
    candidates = []
    for collection in collections:
        identity = f"{collection.get('id', '')} {collection.get('title', '')}".lower()
        if ("sentinel-1" in identity or "sentinel 1" in identity or
                "sentinel-2" in identity or "sentinel 2" in identity):
            candidates.append(collection)
    results["catalog_collections"]["sentinel_candidates"] = [
        {"id": item.get("id"), "title": item.get("title")} for item in candidates
    ]
    for collection in candidates:
        collection_id = collection["id"]
        search_response = session.post(
            f"{API}/search",
            json={**payload, "collections": [collection_id]},
            timeout=90,
        )
        pages, features = collect_pages(session, search_response, method="POST", body=payload)
        results["items"][collection_id] = {
            "status": "CATALOG_ITEMS_FOUND" if features else "NO_ITEMS_IN_QUERY_WINDOW",
            "pages": pages,
            "feature_count": len(features),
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
    out = ROOT / "data" / "copernicus_stac_discovery.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
