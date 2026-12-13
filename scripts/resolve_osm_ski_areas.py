#!/usr/bin/env python3
"""Resolve OSM ski-area candidates with a known-resort control before the target AOI.

OSM geometry is discovery evidence only, not an authoritative resort boundary.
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
from shapely.geometry import LineString, MultiLineString, Point, Polygon, mapping
from shapely.ops import polygonize, unary_union
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "data" / "osm_ski_area_resolution.json"
OUT_GEOJSON = ROOT / "data" / "osm_ski_area_resolution.geojson"
MANIFEST = ROOT / "data" / "MANIFEST.yaml"
ENDPOINT = "https://overpass-api.de/api/interpreter"
RADIUS_M = 15000

CONTROL = {
    "id": "baqueira_beret_control",
    "name": "Baqueira Beret",
    "latitude": 42.6984528,
    "longitude": 0.93492229277209,
    "coordinate_source": "https://www.visitvaldaran.com/item/baqueira-beret/",
}
TARGET = {
    "id": "formigal_panticosa_reference",
    "name": "Formigal and Panticosa (separate station candidates; no selection)",
    "stations_declared": ["Formigal", "Panticosa"],
    "latitude": 42.77,
    "longitude": -0.36,
    "coordinate_source": "Owner-supplied H3 reference point",
}
ATTRIBUTION = "© OpenStreetMap contributors"
LICENSE = "ODbL-1.0"


def make_query(latitude: float, longitude: float) -> str:
    return f"""[out:json][timeout:120];
(
  nwr(around:{RADIUS_M},{latitude},{longitude})["landuse"="winter_sports"];
  nwr(around:{RADIUS_M},{latitude},{longitude})["aerialway"];
  nwr(around:{RADIUS_M},{latitude},{longitude})["piste:type"];
);
out geom;
"""


def overpass_session() -> requests.Session:
    retry = Retry(
        total=5,
        connect=5,
        read=5,
        status=5,
        backoff_factor=2.0,
        backoff_jitter=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"POST"}),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def _coords(geometry: dict) -> list[tuple[float, float]]:
    return [
        (float(point["lon"]), float(point["lat"]))
        for point in (geometry or [])
        if "lon" in point and "lat" in point
    ]


def _relation_polygon(element: dict):
    outer_lines = []
    inner_lines = []
    for member in element.get("members") or []:
        if member.get("type") != "way":
            continue
        coords = _coords(member.get("geometry") or [])
        if len(coords) < 2:
            continue
        line = LineString(coords)
        if member.get("role") == "inner":
            inner_lines.append(line)
        elif member.get("role") in ("outer", ""):
            outer_lines.append(line)
    if not outer_lines:
        return None
    polygons = list(polygonize(unary_union(outer_lines)))
    if not polygons:
        return None
    result = unary_union(polygons)
    if inner_lines:
        holes = list(polygonize(unary_union(inner_lines)))
        if holes:
            result = result.difference(unary_union(holes))
    return result if result.is_valid and not result.is_empty else None


def element_geometry(element: dict):
    element_type = element.get("type")
    tags = element.get("tags") or {}
    if element_type == "node":
        if "lat" not in element or "lon" not in element:
            return None
        return Point(float(element["lon"]), float(element["lat"]))
    if element_type == "way":
        coords = _coords(element.get("geometry") or [])
        if len(coords) < 2:
            return None
        if tags.get("landuse") == "winter_sports" and len(coords) >= 4 and coords[0] == coords[-1]:
            polygon = Polygon(coords)
            if polygon.is_valid and not polygon.is_empty and polygon.area > 0:
                return polygon
        return LineString(coords)
    if element_type == "relation":
        if tags.get("landuse") == "winter_sports":
            polygon = _relation_polygon(element)
            if polygon is not None:
                return polygon
        lines = []
        for member in element.get("members") or []:
            if member.get("type") == "way":
                coords = _coords(member.get("geometry") or [])
                if len(coords) >= 2:
                    lines.append(LineString(coords))
        if not lines:
            return None
        return lines[0] if len(lines) == 1 else MultiLineString(lines)
    return None


def resolve(session: requests.Session, domain: dict) -> tuple[dict, list[dict]]:
    query = make_query(domain["latitude"], domain["longitude"])
    response = session.post(
        ENDPOINT,
        data={"data": query},
        headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (OSM-ski-area-discovery)"},
        timeout=(30, 180),
    )
    response.raise_for_status()
    payload = response.json()
    elements = payload.get("elements") or []
    features = []
    seen = set()
    for element in elements:
        tags = element.get("tags") or {}
        geometry = element_geometry(element)
        if geometry is None:
            continue
        identity = (element.get("type"), element.get("id"))
        if identity in seen:
            continue
        seen.add(identity)
        geom = mapping(geometry)
        properties = {
            "osm_type": element.get("type"),
            "osm_id": element.get("id"),
            "name": tags.get("name"),
            "landuse": tags.get("landuse"),
            "aerialway": tags.get("aerialway"),
            "piste_type": tags.get("piste:type"),
            "source": "OpenStreetMap Overpass API",
            "license": LICENSE,
        }
        features.append({
            "type": "Feature",
            "id": f"{element.get('type')}/{element.get('id')}",
            "geometry": geom,
            "properties": properties,
        })

    area_features = [
        feature for feature in features
        if feature["properties"]["landuse"] == "winter_sports"
        and feature["geometry"]["type"] in ("Polygon", "MultiPolygon")
    ]
    counts = {
        "raw_elements": len(elements),
        "features_with_geometry": len(features),
        "landuse_winter_sports_objects": sum(
            1 for item in elements if (item.get("tags") or {}).get("landuse") == "winter_sports"
        ),
        "landuse_winter_sports_polygons": len(area_features),
        "aerialway_objects": sum(
            1 for item in elements if "aerialway" in (item.get("tags") or {})
        ),
        "piste_type_objects": sum(
            1 for item in elements if "piste:type" in (item.get("tags") or {})
        ),
        "named_features": sum(1 for item in features if item["properties"]["name"]),
    }
    areas = [
        {
            "name": feature["properties"]["name"],
            "osm_type": feature["properties"]["osm_type"],
            "osm_id": feature["properties"]["osm_id"],
            "polygon": feature["geometry"],
            "source": "OpenStreetMap Overpass API",
            "license": LICENSE,
        }
        for feature in area_features
    ]
    result = {
        **domain,
        "radius_m": RADIUS_M,
        "source": "OpenStreetMap Overpass API",
        "source_url": ENDPOINT,
        "attribution": ATTRIBUTION,
        "license": LICENSE,
        "osm_timestamp": (payload.get("osm3s") or {}).get("timestamp_osm_base"),
        "queried_at_utc": datetime.now(timezone.utc).isoformat(),
        "query": query.strip(),
        "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
        "counts": counts,
        "areas": areas,
        "selection": "NONE; candidates only",
    }
    return result, features


def main() -> int:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    session = overpass_session()

    # Mandatory control first: Baqueira Beret is a known ski domain. Its
    # published coordinate is sourced from Visit Val d'Aran.
    control, control_features = resolve(session, CONTROL)
    if control["counts"]["landuse_winter_sports_polygons"] < 1:
        raise RuntimeError(
            "OSM control failed: Baqueira Beret returned no landuse=winter_sports polygon"
        )

    # Only after the control succeeds is the owner-supplied target reference queried.
    target, target_features = resolve(session, TARGET)

    all_features = []
    for domain_id, features in (
        (CONTROL["id"], control_features),
        (TARGET["id"], target_features),
    ):
        for feature in features:
            feature["properties"]["query_domain"] = domain_id
            all_features.append(feature)

    output = {
        "schema_version": "1.0",
        "status": "DISCOVERY_ONLY",
        "control": control,
        "target": target,
        "selection": "NONE; no station or OSM polygon promoted to official boundary",
        "source": "OpenStreetMap Overpass API",
        "attribution": ATTRIBUTION,
        "license": LICENSE,
    }
    geojson = {
        "type": "FeatureCollection",
        "name": "OSM ski-area discovery candidates",
        "attribution": ATTRIBUTION,
        "license": LICENSE,
        "features": all_features,
    }
    geojson_bytes = (json.dumps(geojson, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    OUT_GEOJSON.write_bytes(geojson_bytes)
    geojson_sha256 = hashlib.sha256(geojson_bytes).hexdigest()
    output["geojson_file"] = str(OUT_GEOJSON.relative_to(ROOT))
    output["geojson_sha256"] = geojson_sha256
    OUT_JSON.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    summary_sha256 = hashlib.sha256(OUT_JSON.read_bytes()).hexdigest()

    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    datasets = manifest.setdefault("datasets", [])
    entry = next(
        (item for item in datasets if item.get("dataset_id") == "osm_ski_area_resolution"),
        None,
    )
    if entry is None:
        entry = {"dataset_id": "osm_ski_area_resolution"}
        datasets.append(entry)
    entry.update({
        "id": "osm_ski_area_resolution",
        "name": "OpenStreetMap ski-area polygons and infrastructure candidates",
        "source": "OpenStreetMap Overpass API",
        "url": ENDPOINT,
        "license": LICENSE,
        "license_or_tos": LICENSE,
        "attribution": ATTRIBUTION,
        "data_type": "ski_area_polygon_and_infrastructure",
        "status": "DESCARGADA" if target_features else "NO_INTEGRADA",
        "crs": "EPSG:4326",
        "resolution": "OSM vector; positional accuracy not established",
        "spatial_resolution": "OSM vector; positional accuracy not established",
        "coverage": "Overpass around 15000 m from 42.77,-0.36; returned objects may extend beyond the search circle",
        "reference_point": {"latitude": TARGET["latitude"], "longitude": TARGET["longitude"]},
        "radius_m": RADIUS_M,
        "downloaded_at": target["queried_at_utc"],
        "valid_at": target["osm_timestamp"],
        "sha256": geojson_sha256,
        "summary_sha256": summary_sha256,
        "raw_element_count": target["counts"]["raw_elements"],
        "feature_count": len(target_features),
        "landuse_winter_sports_polygon_count": target["counts"]["landuse_winter_sports_polygons"],
        "aerialway_object_count": target["counts"]["aerialway_objects"],
        "piste_type_object_count": target["counts"]["piste_type_objects"],
        "named_feature_count": target["counts"]["named_features"],
        "control_domain": CONTROL["name"],
        "control_status": "PASS",
        "control_polygon_count": control["counts"]["landuse_winter_sports_polygons"],
        "query_sha256": target["query_sha256"],
        "control_query_sha256": control["query_sha256"],
        "file": str(OUT_GEOJSON.relative_to(ROOT)),
        "summary_file": str(OUT_JSON.relative_to(ROOT)),
        "artifact_run_id": os.getenv("GITHUB_RUN_ID"),
        "artifact_id": None,
        "artifact_sha256": None,
        "commit_sha": os.getenv("GITHUB_SHA"),
        "station_selection": "NONE",
        "official_boundary": False,
        "model_integration": False,
        "temporal_resolution": "OSM snapshot timestamp",
        "latency": "Overpass response latency recorded by workflow, not a freshness guarantee",
        "reason": "Downloaded discovery candidates only; OSM polygons are not official resort boundaries and are not integrated into the prediction engine.",
        "notes": "Control query runs first against Baqueira Beret. Target query covers the owner-supplied 42.77,-0.36 reference point and a 15 km Overpass search radius. No station is selected.",
    })
    MANIFEST.write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    print(json.dumps({
        "control": {
            "name": control["name"],
            "counts": control["counts"],
            "areas": [
                {key: area[key] for key in ("name", "osm_type", "osm_id")}
                for area in control["areas"]
            ],
        },
        "target": {
            "name": target["name"],
            "reference": [target["latitude"], target["longitude"]],
            "radius_m": RADIUS_M,
            "counts": target["counts"],
            "areas": [
                {key: area[key] for key in ("name", "osm_type", "osm_id")}
                for area in target["areas"]
            ],
            "selection": target["selection"],
        },
        "output_json": str(OUT_JSON.relative_to(ROOT)),
        "output_geojson": str(OUT_GEOJSON.relative_to(ROOT)),
        "geojson_sha256": geojson_sha256,
        "summary_sha256": summary_sha256,
        "manifest": str(MANIFEST.relative_to(ROOT)),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
