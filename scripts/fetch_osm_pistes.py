#!/usr/bin/env python3
"""Discover named downhill/nordic piste geometries from Overpass by bbox.

The default rectangle is a discovery AOI enclosing the Formigal and Panticosa
resort reference locations; it is not an authoritative resort boundary.
Override with OSM_BBOX='south,west,north,east' when a surveyed station bbox exists.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from pyproj import Transformer
from shapely.geometry import LineString, MultiLineString, mapping
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "osm_pistes_candidate.geojson"
QUERY_OUT = ROOT / "data" / "osm_overpass_query.txt"
MANIFEST = ROOT / "data" / "MANIFEST.yaml"
ENDPOINT = os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
# Coarse discovery envelope around the two published resort reference locations.
BBOX_TEXT = os.getenv("OSM_BBOX", "42.64,-0.48,42.84,-0.20")
SOUTH, WEST, NORTH, EAST = [float(value) for value in BBOX_TEXT.split(",")]
if not (-90 <= SOUTH < NORTH <= 90 and -180 <= WEST < EAST <= 180):
    raise ValueError("OSM_BBOX must be south,west,north,east within WGS84 bounds")
QUERY = f'''[out:json][timeout:120];
nwr["piste:type"~"^(downhill|nordic)$"]["name"]({SOUTH},{WEST},{NORTH},{EAST});
out geom;
'''


def element_lines(element):
    if element.get("type") == "way":
        coords = element.get("geometry") or []
        if len(coords) >= 2:
            yield [(float(p["lon"]), float(p["lat"])) for p in coords]
    elif element.get("type") == "relation":
        for member in element.get("members") or []:
            coords = member.get("geometry") or []
            if member.get("type") == "way" and len(coords) >= 2:
                yield [(float(p["lon"]), float(p["lat"])) for p in coords]


def main() -> int:
    stamp = datetime.now(timezone.utc).isoformat()
    QUERY_OUT.parent.mkdir(parents=True, exist_ok=True)
    QUERY_OUT.write_text(QUERY, encoding="utf-8")
    session = requests.Session()
    retry = Retry(
        total=5, connect=5, read=5, status=5, backoff_factor=2.0,
        backoff_jitter=0.5, status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"POST"}), respect_retry_after_header=True,
        raise_on_status=False,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    response = session.post(
        ENDPOINT, data={"data": QUERY},
        headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public-data-discovery)"},
        timeout=(30, 180),
    )
    response.raise_for_status()
    payload = response.json()
    elements = payload.get("elements") or []
    features, seen = [], set()
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    for element in elements:
        parts = []
        for coords in element_lines(element):
            if not all(-180 <= lon <= 180 and -90 <= lat <= 90 for lon, lat in coords):
                continue
            line = LineString(coords)
            if line.is_valid and not line.is_empty and line.length > 0:
                parts.append(line)
        if not parts:
            continue
        geometry = parts[0] if len(parts) == 1 else MultiLineString(parts)
        if not geometry.is_valid or geometry.is_empty:
            continue
        projected = transform(transformer.transform, geometry)
        if projected.is_empty or not projected.is_valid:
            continue
        key = geometry.wkb
        if key in seen:
            continue
        seen.add(key)
        tags = element.get("tags") or {}
        features.append({
            "type": "Feature",
            "geometry": mapping(geometry),
            "properties": {
                "osm_type": element.get("type"),
                "osm_id": element.get("id"),
                "name": tags.get("name"),
                "piste_type": tags.get("piste:type"),
                "source_crs": "EPSG:4326",
                "validation_crs": "EPSG:25830",
                "license": "ODbL-1.0",
            },
        })

    result = {
        "dataset_id": "osm_pistes_formigal_panticosa",
        "url": ENDPOINT,
        "query": QUERY.strip(),
        "bbox_south_west_north_east": [SOUTH, WEST, NORTH, EAST],
        "bbox_status": "PROVISIONAL_DISCOVERY_AOI_NOT_OFFICIAL_RESORT_BOUNDARY",
        "queried_at": stamp,
        "osm_timestamp": (payload.get("osm3s") or {}).get("timestamp_osm_base"),
        "raw_element_count": len(elements),
        "valid_geometry_count": len(features),
        "feature_names": sorted({f["properties"]["name"] for f in features}),
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
        "crs": "EPSG:4326",
        "validation_crs": "EPSG:25830",
        "status": "DESCARGADA" if features else "NO_INTEGRADA",
        "reason": (
            "Downloaded candidate geometries; no official resort polygon or piste-catalogue match has been established."
            if features else "Overpass returned no named downhill/nordic piste geometries in the configured bbox."
        ),
    }
    if features:
        document = {
            "type": "FeatureCollection",
            "name": "OSM named downhill and nordic piste candidates",
            "attribution": result["attribution"],
            "license": result["license"],
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
            "features": features,
        }
        encoded = (json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        OUT.write_bytes(encoded)
        result["sha256"] = hashlib.sha256(encoded).hexdigest()
        result["output"] = str(OUT.relative_to(ROOT))
    else:
        result["sha256"] = None
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    entry = next(item for item in manifest["datasets"] if item["dataset_id"] == result["dataset_id"])
    entry.update({
        "id": result["dataset_id"], "name": "OpenStreetMap named piste geometries",
        "url": ENDPOINT, "license": "ODbL-1.0", "attribution": result["attribution"],
        "spatial_resolution": "OSM vector geometry; positional accuracy not established",
        "temporal_resolution": "OSM snapshot timestamp",
        "latency": "Overpass response latency recorded by workflow, not a data freshness guarantee",
        "crs": result["crs"], "downloaded_at": stamp if features else None,
        "valid_at": result["osm_timestamp"], "sha256": result["sha256"],
        "status": result["status"], "reason": result["reason"],
        "bbox": result["bbox_south_west_north_east"],
        "raw_element_count": len(elements), "feature_count": len(features),
        "query_file": str(QUERY_OUT.relative_to(ROOT)),
    })
    MANIFEST.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
