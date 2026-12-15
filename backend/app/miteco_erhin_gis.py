"""Read-only discovery of official MITECO ERHIN snow-network WMS layers."""
from __future__ import annotations

import asyncio
import copy
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
from datetime import datetime, timezone

import httpx

SERVICES = {
    "snow_stakes": {
        "title": "ERHIN snow stakes (measurement points)",
        "url": "https://gis.miteco.gob.es/geoserver/agua/Pertigas_Erhin/wms",
        "fallback_url": "https://wms.mapama.gob.es/sig/Agua/ERHIN/Pertigas/wms.aspx",
    },
    "telenivometers": {
        "title": "ERHIN telenivometers (continuous snow monitoring)",
        "url": "https://gis.miteco.gob.es/geoserver/agua/Telenivometros_Erhin/wms",
        "fallback_url": "https://wms.mapama.gob.es/sig/Agua/Telenivometros/wms.aspx",
    },
    "snow_subbasins": {
        "title": "ERHIN snow sub-basins",
        "url": "https://gis.miteco.gob.es/geoserver/agua/Subcuencas_Nivales/wms",
        "fallback_url": "https://wms.mapama.gob.es/sig/Agua/SubcuencasNivales/wms.aspx",
    },
    "glaciers": {
        "title": "ERHIN Spanish Pyrenees glaciers",
        "url": "https://wms.mapama.gob.es/sig/Agua/ERHIN/Glaciares/wms.aspx",
    },
}
OFFICIAL_DOWNLOADS = [
    {"dataset":"ERHIN snow stakes","format":"SHP","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=pertigas_peninsula_etrs89.zip"},
    {"dataset":"ERHIN snow stakes","format":"GML INSPIRE","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-pertigas_erhin.zip"},
    {"dataset":"ERHIN telenivometers","format":"SHP","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=telenivometros_etrs89.zip"},
    {"dataset":"ERHIN telenivometers","format":"GML INSPIRE","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-telenivometros_erhin.zip"},
    {"dataset":"ERHIN snow sub-basins","format":"SHP","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=subcuencas_nivales_etrs89.zip"},
    {"dataset":"ERHIN snow sub-basins","format":"GML INSPIRE","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-subcuencasnivales.zip"},
    {"dataset":"ERHIN Spanish Pyrenees glaciers","format":"SHP","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=glaciares_etrs89.zip"},
    {"dataset":"ERHIN Spanish Pyrenees glaciers","format":"GML INSPIRE","url":"https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-glaciares_erhih.zip"},
]
TIMEOUT = httpx.Timeout(12.0, connect=5.0)
MAX_CAPABILITIES_BYTES = 4 * 1024 * 1024
CACHE_TTL = 21600
_cache: tuple[float, dict] | None = None
_lock = asyncio.Lock()


def parse_wms_capabilities(xml_text: str, *, service_id: str, service_url: str) -> dict:
    if len(xml_text.encode("utf-8")) > MAX_CAPABILITIES_BYTES:
        raise ValueError("erhin_wms_capabilities_oversized")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError("erhin_wms_capabilities_invalid_xml") from exc
    layers = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "Layer":
            continue
        values = {}
        for child in list(element):
            key = child.tag.rsplit("}", 1)[-1]
            if key in {"Name", "Title", "CRS", "SRS"} and child.text:
                values.setdefault(key, []).append(child.text.strip())
        names = values.get("Name", [])
        if not names:
            continue
        layers.append({
            "name": names[0],
            "title": (values.get("Title") or [names[0]])[0],
            "crs": values.get("CRS", values.get("SRS", [])),
        })
    # Deduplicate nested Layer entries while preserving their advertised names.
    unique = {item["name"]: item for item in layers}
    return {
        "service_id": service_id,
        "title": SERVICES[service_id]["title"],
        "url": service_url,
        "status": "AVAILABLE" if unique else "NO_LAYERS_DISCOVERED",
        "layers": list(unique.values()),
    }


async def fetch_miteco_erhin_wms_layers(*, force_refresh: bool = False) -> dict:
    global _cache
    now = time.monotonic()
    if not force_refresh and _cache and now < _cache[0]:
        result = copy.deepcopy(_cache[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        if not force_refresh and _cache and now < _cache[0]:
            result = copy.deepcopy(_cache[1])
            result["served_from_cache"] = True
            return result
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent":"NivoFusion-Pyrenees/0.6.1 (MITECO public ERHIN GIS)"}) as client:
            async def fetch_one(service_id: str, service: dict) -> dict:
                urls = [service["url"]] + ([service["fallback_url"]] if service.get("fallback_url") else [])
                for service_url in urls:
                    parsed_url = urlparse(service_url)
                    if parsed_url.scheme != "https" or parsed_url.hostname not in {"gis.miteco.gob.es", "wms.mapama.gob.es"}:
                        continue
                    try:
                        response = await client.get(
                            service_url,
                            params={"service":"WMS","request":"GetCapabilities","version":"1.3.0"},
                        )
                        response.raise_for_status()
                        if len(response.content) > MAX_CAPABILITIES_BYTES:
                            raise ValueError("erhin_wms_capabilities_oversized")
                        result = parse_wms_capabilities(response.text, service_id=service_id, service_url=service_url)
                        result["http_status"] = response.status_code
                        if result["status"] == "AVAILABLE":
                            result["fallback_used"] = service_url != service["url"]
                            return result
                    except (httpx.HTTPError, ValueError):
                        continue
                return {"service_id":service_id,"title":service["title"],"url":service["url"],
                        "status":"UNAVAILABLE","layers":[]}
            results = await asyncio.gather(*(fetch_one(key, value) for key,value in SERVICES.items()))
        available = sum(item["status"] == "AVAILABLE" for item in results)
        payload = {
            "source_id":"MITECO_ERHIN_GIS",
            "source_owner":"Ministerio para la Transición Ecológica y el Reto Demográfico",
            "status":"AVAILABLE" if available == len(results) else "PARTIAL" if available else "UNAVAILABLE",
            "retrieved_at":datetime.now(timezone.utc).isoformat(),
            "services":results,
            "official_downloads": [item for item in OFFICIAL_DOWNLOADS if urlparse(item["url"]).scheme == "https" and urlparse(item["url"]).hostname == "gis.miteco.gob.es"],
            "cartographic_scale":"1:25,000",
            "coordinate_reference":"ETRS89 / UTM zone 30N (EPSG:25830)",
            "reuse":"MITECO states the ERHIN cartography may be used freely and free of charge with attribution.",
            "attribution":"© Ministerio para la Transición Ecológica y el Reto Demográfico",
            "reuse":"MITECO states the ERHIN cartography may be used freely and free of charge with attribution.",
            "dataset_update_date":"2022-03-02",
            "limitations":[
                "The published ERHIN network inventory is cartography, not a live snow-depth feed.",
                "MITECO describes 113 snow stakes and 11 telenivometers in the Pyrenees; the national datasets also cover other mountain ranges.",
                "Official SHP and GML INSPIRE download links are exposed separately from WMS display layers; they are not silently treated as live observations.",
                "Layer visibility and feature coverage must be checked against the live WMS response.",
                "No point is assigned to an individual ski piste without a spatial and scientific validation step."
            ],
            "served_from_cache":False,
        }
        if available:
            _cache = (time.monotonic() + CACHE_TTL, copy.deepcopy(payload))
        return payload
