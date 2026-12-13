#!/usr/bin/env python3
"""Download candidate downhill piste ways from OSM; never silently promote unverified data."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
from pyproj import Transformer
from shapely.geometry import LineString, mapping
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "osm_pistes_candidate.geojson"
MANIFEST = ROOT / "data" / "MANIFEST.yaml"
ENDPOINT = os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
REFERENCE = ( -0.36, 42.77 )  # lon, lat
# Discovery AOI only: a 15 km radius around the supplied reference point.
# This is NOT a station boundary and cannot promote the data to VERIFIED.
SEARCH_RADIUS_M = int(os.getenv("OSM_SEARCH_RADIUS_M", "15000"))
QUERY = f"""
[out:json][timeout:90];
way["piste:type"="downhill"](around:{SEARCH_RADIUS_M},{REFERENCE[1]},{REFERENCE[0]});
out tags geom;
"""


def main() -> int:
    stamp = datetime.now(timezone.utc).isoformat()
    entry = {
        "dataset_id": "osm_pistes_formigal_panticosa",
        "source": "OpenStreetMap Overpass API",
        "url": ENDPOINT,
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
        "status": "NO_INTEGRADA",
        "downloaded_at": None,
        "valid_at": None,
        "sha256": None,
        "crs": "EPSG:4326",
        "target_crs": "EPSG:25830",
        "coverage": "not_checked",
        "search_radius_m": SEARCH_RADIUS_M,
        "coverage_warning": "Discovery radius around the reference point, not an official resort boundary.",
        "feature_count": 0,
        "duplicate_count": 0,
        "rejection_reasons": [],
    }
    try:
        response = requests.post(ENDPOINT, data={"data": QUERY}, timeout=120)
        response.raise_for_status()
        payload = response.json()
        osm_timestamp = payload.get("osm3s", {}).get("timestamp_osm_base")
        features, seen = [], set()
        transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
        for element in payload.get("elements", []):
            coords = element.get("geometry") or []
            if len(coords) < 2:
                continue
            points = [(float(p["lon"]), float(p["lat"])) for p in coords]
            if not all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in points):
                entry["rejection_reasons"].append(f"invalid_coordinate:{element.get('id')}")
                continue
            geom = LineString(points)
            if geom.is_empty or not geom.is_valid or geom.length == 0:
                entry["rejection_reasons"].append(f"invalid_geometry:{element.get('id')}")
                continue
            forward = tuple((round(x, 7), round(y, 7)) for x, y in points)
            reverse = tuple(reversed(forward))
            key = min(forward, reverse)
            if key in seen:
                entry["duplicate_count"] += 1
                continue
            seen.add(key)
            projected = transform(transformer.transform, geom)
            if projected.is_empty or not projected.is_valid:
                entry["rejection_reasons"].append(f"projection_failed:{element.get('id')}")
                continue
            features.append({
                "type": "Feature",
                "geometry": mapping(geom),
                "properties": {
                    "osm_type": element.get("type"),
                    "osm_id": element.get("id"),
                    "name": element.get("tags", {}).get("name"),
                    "piste_type": element.get("tags", {}).get("piste:type"),
                    "source_crs": "EPSG:4326",
                    "validated_target_crs": "EPSG:25830",
                    "license": "ODbL-1.0",
                },
            })
        if not features:
            raise RuntimeError("Overpass returned no valid downhill piste geometries in the reference-point discovery radius")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        document = {
            "type": "FeatureCollection",
            "name": "OSM downhill piste candidates",
            "attribution": "© OpenStreetMap contributors",
            "license": "ODbL-1.0",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
            "features": features,
        }
        encoded = (json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        OUT.write_bytes(encoded)
        digest = hashlib.sha256(encoded).hexdigest()
        # The point check is deliberately conservative: a feature-bounds match is
        # only a coarse screen, not proof that the resort polygon covers the point.
        all_x = [p[0] for f in features for p in f["geometry"]["coordinates"]]
        all_y = [p[1] for f in features for p in f["geometry"]["coordinates"]]
        bbox_contains_reference = min(all_x) <= REFERENCE[0] <= max(all_x) and min(all_y) <= REFERENCE[1] <= max(all_y)
        entry.update({
            "downloaded_at": stamp,
            "valid_at": osm_timestamp,
            "sha256": digest,
            "feature_count": len(features),
            "coverage": {
                "bbox_contains_reference_point": bbox_contains_reference,
                "reference_point": {"lon": REFERENCE[0], "lat": REFERENCE[1]},
                "warning": "Bounding-box check and discovery radius are not official resort polygon coverage; dataset remains NO_INTEGRADA.",
            },
            "output": str(OUT.relative_to(ROOT)),
            "status": "NO_INTEGRADA",
        })
        print(json.dumps(entry, ensure_ascii=False, indent=2))
    except Exception as exc:
        entry["rejection_reasons"].append(f"{type(exc).__name__}:{exc}")
        print(json.dumps(entry, ensure_ascii=False, indent=2))
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    for dataset in manifest["datasets"]:
        if dataset["dataset_id"] == entry["dataset_id"]:
            dataset.update({k: v for k, v in entry.items() if k not in {"dataset_id", "source", "url", "license"}})
            break
    MANIFEST.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
