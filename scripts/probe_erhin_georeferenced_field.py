#!/usr/bin/env python3
"""Read-only live probe for exact ERHIN field-measurement/GIS joins."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
import httpx
import ssl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.erhin_field_campaigns import load_erhin_field_campaigns
from app.miteco_erhin_gis import (
    fetch_miteco_erhin_gis_inventory, fetch_miteco_erhin_wms_layers,
    fetch_miteco_erhin_wms_feature_info, join_erhin_field_campaigns_to_gis,
)



def _normalise_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(value or ""))
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^A-Z0-9]", "", ascii_text.upper())


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    value = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def build_candidate_crosswalks(observations: list[dict], stations: list[dict], wms_info: dict) -> list[dict]:
    """Create review-only candidates; never promote them to exact GIS joins."""
    station_by_name = {
        _normalise_name(item["name"]): item
        for item in stations
    }
    features = [
        feature
        for result in wms_info.get("results", [])
        for feature in result.get("features", [])
    ]
    candidates = []
    for observation in observations:
        if observation.get("observation_status") != "MEASURED":
            continue
        if observation.get("instrument") != "Telenivómetro" or observation.get("name_conflict"):
            continue
        name = _normalise_name(observation.get("station_name", ""))
        station = station_by_name.get(name)
        if not station:
            continue
        try:
            observation_elevation = int(observation["elevation_m"])
            station_elevation = int(station["elevation_m"])
        except (KeyError, TypeError, ValueError):
            continue
        if observation_elevation != station_elevation:
            continue
        for feature in features:
            properties = feature.get("properties") or {}
            raw_name = str(properties.get("Nombre del telenivómetro", ""))
            feature_name = _normalise_name(re.sub(r"_TN$", "", raw_name, flags=re.IGNORECASE))
            if feature_name != name:
                continue
            coordinates = (feature.get("geometry") or {}).get("coordinates") or []
            if len(coordinates) < 2:
                continue
            first, second = float(coordinates[0]), float(coordinates[1])
            distance_lat_lon = _haversine_m(float(station["lat"]), float(station["lon"]), first, second)
            distance_lon_lat = _haversine_m(float(station["lat"]), float(station["lon"]), second, first)
            if distance_lat_lon <= 1000 and distance_lon_lat > 100_000:
                axis_order = "LATITUDE_LONGITUDE_SUPPORTED_BY_LOCAL_COORDINATE_CHECK"
                distance_m = distance_lat_lon
            elif distance_lon_lat <= 1000 and distance_lat_lon > 100_000:
                axis_order = "LONGITUDE_LATITUDE_SUPPORTED_BY_LOCAL_COORDINATE_CHECK"
                distance_m = distance_lon_lat
            else:
                continue
            candidates.append({
                "status": "CANDIDATE_CROSSWALK_REQUIRES_OFFICIAL_CODE_CONFIRMATION",
                "campaign_id": observation["campaign_id"],
                "measured_at": observation["measured_at"],
                "field_station_code": observation["station_code"],
                "field_station_name": observation["station_name"],
                "field_elevation_m": observation["elevation_m"],
                "measured_snow_depth_cm": observation["snow_depth_cm"],
                "relative_density": observation.get("relative_density"),
                "inventory_station_id": station["id"],
                "inventory_station_name": station["name"],
                "inventory_elevation_m": station["elevation_m"],
                "wms_feature_id": feature.get("id"),
                "wms_station_name": raw_name,
                "wms_station_code": properties.get("Cód. del telenivómetro"),
                "wms_coordinates_raw": [first, second],
                "wms_coordinate_axis_order_candidate": axis_order,
                "distance_from_published_station_point_m": round(distance_m, 1),
                "field_vs_inventory_elevation_difference_m": int(observation["elevation_m"]) - int(station["elevation_m"]),
                "field_vs_wms_code_crosswalk": "NOT_ESTABLISHED",
                "eligible_for_independent_point_validation": False,
                "exclusion_reason": "Station identity is plausible by name, elevation and WMS geometry, but the report station code and WMS code have no verified official crosswalk.",
            })
    return candidates


async def discover_catalog_resources():
    """Read-only CKAN metadata discovery; no robots bypass and no file download."""
    base = "https://catalogo.datosabiertos.miteco.gob.es/catalogo"
    datasets = {
        "ERHIN_SNOW_STAKES": "8a82bf1c-238f-4184-b37c-955e68ecc23d",
        "ERHIN_TELENIVOMETERS": "533e50fe-0a30-4aea-b31c-6f5ae36e0e40",
    }
    output = {"catalogue_base": base, "datasets": {}, "notice": "Metadata discovery only; resource downloads require separate robots and licence checks."}
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(12.0, connect=5.0), follow_redirects=True,
        headers={"User-Agent": "NivoFusion-Pyrenees-public-source-audit/1.0", "Accept": "application/json"},
        verify=ssl.create_default_context(),
    ) as client:
        for name, dataset_id in datasets.items():
            url = f"{base}/api/3/action/package_show"
            try:
                response = await client.get(url, params={"id": dataset_id})
                item = {"dataset_id": dataset_id, "http_status": response.status_code}
                if response.status_code == 200:
                    payload = response.json()
                    item["success"] = payload.get("success") is True
                    result = payload.get("result") or {}
                    item["title"] = result.get("title")
                    item["license_title"] = result.get("license_title")
                    item["resources"] = [{
                        "id": resource.get("id"),
                        "name": resource.get("name"),
                        "format": resource.get("format"),
                        "url": resource.get("url"),
                        "resource_type": resource.get("resource_type"),
                    } for resource in result.get("resources", [])]
                else:
                    item["response_excerpt"] = response.text[:500]
                output["datasets"][name] = item
            except (httpx.HTTPError, ValueError) as exc:
                output["datasets"][name] = {"dataset_id": dataset_id, "error": type(exc).__name__, "detail": str(exc)[:300]}
    return output


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("artifacts/erhin-georeferenced-field-probe.json"))
    args = parser.parse_args()
    field = load_erhin_field_campaigns()
    catalogue = await discover_catalog_resources()
    # MITECO explicitly publishes these WMS endpoints on its ERHIN download page.
    # This is a read-only GetCapabilities request, separate from GML downloads.
    wms = await fetch_miteco_erhin_wms_layers(force_refresh=True)
    station_data = json.loads((ROOT / "data" / "erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
    wms_points = [item for item in station_data["stations"] if item["id"] in {"N002", "N004"}]
    wms_feature_info = await fetch_miteco_erhin_wms_feature_info(wms_points, service_id="telenivometers")
    wms_snow_stake_feature_info = await fetch_miteco_erhin_wms_feature_info(wms_points, service_id="snow_stakes")
    gis = await fetch_miteco_erhin_gis_inventory(force_refresh=True)
    joined = join_erhin_field_campaigns_to_gis(field, gis)
    candidate_crosswalks = build_candidate_crosswalks(
        joined.get("observations", []), station_data["stations"], wms_feature_info,
    )
    report = {
        "field_campaign_source_id": field.get("source_id"),
        "official_open_data_catalogue": catalogue,
        "official_wms_layers": wms,
        "official_wms_feature_info": wms_feature_info,
        "official_wms_snow_stake_feature_info": wms_snow_stake_feature_info,
        "candidate_field_wms_crosswalks": candidate_crosswalks,
        "candidate_field_wms_crosswalk_count": len(candidate_crosswalks),
        "gis_inventory_status": gis.get("status"),
        "gis_datasets": [{
            "dataset": item.get("dataset"),
            "feature_count": item.get("feature_count"),
            "sha256": item.get("sha256"),
            "crs": item.get("crs"),
            "status": item.get("status", "PARSED"),
        } for item in gis.get("datasets", [])],
        "join": joined,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "wms_status": wms.get("status"),
        "wms_available_services": sum(item.get("status") == "AVAILABLE" for item in wms.get("services", [])),
        "wms_feature_info_status": wms_feature_info.get("status"),
        "wms_feature_info_feature_count": sum(item.get("feature_count", 0) for item in wms_feature_info.get("results", [])),
        "gis_inventory_status": gis.get("status"),
        "datasets_parsed": gis.get("datasets_parsed"),
        "matched_point_count": joined.get("matched_point_count"),
        "eligible_independent_point_validation_count": joined.get("eligible_independent_point_validation_count"),
        "unmatched_or_excluded_count": joined.get("unmatched_or_excluded_count"),
        "output": str(args.output),
    }, ensure_ascii=False))
    if gis.get("status") == "ROBOTS_UNVERIFIED":
        print("BLOCKED_ROBOTS_UNVERIFIED: no GML download was attempted.")
        return
    if joined.get("matched_point_count", 0) < 1:
        raise SystemExit(2)
    if joined.get("eligible_independent_point_validation_count", 0) < 1:
        raise SystemExit(3)


if __name__ == "__main__":
    asyncio.run(run())
