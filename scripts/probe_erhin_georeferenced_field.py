#!/usr/bin/env python3
"""Read-only live probe for exact ERHIN field-measurement/GIS joins."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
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
    wms_feature_info = await fetch_miteco_erhin_wms_feature_info(wms_points)
    gis = await fetch_miteco_erhin_gis_inventory(force_refresh=True)
    joined = join_erhin_field_campaigns_to_gis(field, gis)
    report = {
        "field_campaign_source_id": field.get("source_id"),
        "official_open_data_catalogue": catalogue,
        "official_wms_layers": wms,
        "official_wms_feature_info": wms_feature_info,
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
