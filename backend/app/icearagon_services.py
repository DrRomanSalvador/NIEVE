"""Read-only ICEARAGON WCS/WMS/ATOM catalogue discovery for official terrain products."""
from __future__ import annotations

import asyncio
import copy
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
from typing import Any

import httpx

WCS_URL = "https://icearagon.aragon.es/arcgis/services/AragonReferencia/mde/MapServer/WCSServer"
ATOM_URL = "https://icearagon.aragon.es/atom/ICEARAGON.aragon.es.xml"
WMS_URLS = {
    "orthophoto_current": "https://icearagon.aragon.es/AragonFoto",
    "orthophoto_historical": "https://icearagon.aragon.es/AragonFotos",
}
ALLOWED_HOST = "icearagon.aragon.es"
TIMEOUT = httpx.Timeout(18.0, connect=6.0)
MAX_XML_BYTES = 8 * 1024 * 1024
MAX_ITEMS = 2000
CACHE_TTL_SECONDS = 21600
_cache: tuple[float, dict[str, Any]] | None = None
_lock = asyncio.Lock()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(element: ET.Element, name: str) -> str | None:
    for child in list(element):
        if _local(child.tag) == name and child.text:
            return child.text.strip()
    return None


def _parse_xml(payload: bytes, *, source: str) -> ET.Element:
    if not payload or len(payload) > MAX_XML_BYTES:
        raise ValueError(f"{source}_xml_empty_or_oversized")
    try:
        return ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError(f"{source}_xml_invalid") from exc


def parse_icearagon_wcs_capabilities(payload: bytes) -> list[dict[str, str | None]]:
    root = _parse_xml(payload, source="icearagon_wcs_capabilities")
    if _local(root.tag) != "WCS_Capabilities":
        raise ValueError("icearagon_wcs_capabilities_root_invalid")
    coverages = []
    for element in root.iter():
        if _local(element.tag) not in {"CoverageOfferingBrief", "CoverageSummary"}:
            continue
        name = _text(element, "name") or _text(element, "CoverageId")
        label = _text(element, "label") or _text(element, "Title")
        if name or label:
            coverages.append({"name": name, "label": label})
    unique = {(item["name"], item["label"]): item for item in coverages}
    return list(unique.values())[:MAX_ITEMS]


def parse_icearagon_wms_capabilities(payload: bytes) -> list[dict[str, str | None]]:
    root = _parse_xml(payload, source="icearagon_wms_capabilities")
    if _local(root.tag) not in {"WMS_Capabilities", "WMT_MS_Capabilities"}:
        raise ValueError("icearagon_wms_capabilities_root_invalid")
    layers = []
    for element in root.iter():
        if _local(element.tag) != "Layer":
            continue
        name = _text(element, "Name")
        title = _text(element, "Title")
        if name or title:
            layers.append({"name": name, "title": title})
    unique = {(item["name"], item["title"]): item for item in layers}
    return list(unique.values())[:MAX_ITEMS]


def parse_icearagon_atom_feed(payload: bytes) -> list[dict[str, str | None]]:
    root = _parse_xml(payload, source="icearagon_atom_feed")
    if _local(root.tag) != "feed":
        raise ValueError("icearagon_atom_feed_root_invalid")
    entries = []
    for element in root.iter():
        if _local(element.tag) != "entry":
            continue
        item: dict[str, str | None] = {
            "id": _text(element, "id"),
            "title": _text(element, "title"),
            "updated": _text(element, "updated"),
            "summary": _text(element, "summary"),
            "link": None,
        }
        for child in list(element):
            if _local(child.tag) == "link":
                href = child.attrib.get("href")
                if href and urlparse(href).scheme == "https" and urlparse(href).hostname == ALLOWED_HOST:
                    item["link"] = href
                    break
        if item["id"] or item["title"]:
            entries.append(item)
    return entries[:MAX_ITEMS]


async def _get_xml(client: httpx.AsyncClient, url: str, params: dict[str, str] | None = None) -> bytes:
    response = await client.get(url, params=params)
    response.raise_for_status()
    if response.url.host != ALLOWED_HOST:
        raise ValueError("icearagon_service_redirect_host_rejected")
    if len(response.content) > MAX_XML_BYTES:
        raise ValueError("icearagon_service_response_oversized")
    return response.content


async def fetch_icearagon_official_services(*, force_refresh: bool = False) -> dict[str, Any]:
    """Discover official 5 m/20 m WCS coverages, orthophoto WMS layers and ATOM downloads."""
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
        async with httpx.AsyncClient(
            timeout=TIMEOUT, follow_redirects=True,
            headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public ICEARAGON service catalogue)"},
        ) as client:
            async def get_wcs():
                try:
                    xml = await _get_xml(client, WCS_URL, {
                        "service": "WCS", "request": "GetCapabilities", "version": "1.0.0",
                    })
                    items = parse_icearagon_wcs_capabilities(xml)
                    return {"status": "AVAILABLE" if items else "EMPTY", "url": WCS_URL,
                            "coverages": items, "count": len(items)}
                except Exception as exc:
                    return {"status": "UNAVAILABLE", "url": WCS_URL, "coverages": [],
                            "count": 0, "error_code": type(exc).__name__}

            async def get_wms(key: str, url: str):
                try:
                    xml = await _get_xml(client, url, {"service": "WMS", "request": "GetCapabilities"})
                    items = parse_icearagon_wms_capabilities(xml)
                    return {"status": "AVAILABLE" if items else "EMPTY", "url": url,
                            "layers": items, "count": len(items)}
                except Exception as exc:
                    return {"status": "UNAVAILABLE", "url": url, "layers": [],
                            "count": 0, "error_code": type(exc).__name__}

            async def get_atom():
                try:
                    xml = await _get_xml(client, ATOM_URL)
                    items = parse_icearagon_atom_feed(xml)
                    return {"status": "AVAILABLE" if items else "EMPTY", "url": ATOM_URL,
                            "entries": items, "count": len(items)}
                except Exception as exc:
                    return {"status": "UNAVAILABLE", "url": ATOM_URL, "entries": [],
                            "count": 0, "error_code": type(exc).__name__}

            wcs, current, historical, atom = await asyncio.gather(
                get_wcs(),
                get_wms("orthophoto_current", WMS_URLS["orthophoto_current"]),
                get_wms("orthophoto_historical", WMS_URLS["orthophoto_historical"]),
                get_atom(),
            )
        services = {
            "wcs_terrain": wcs,
            "wms_orthophoto_current": current,
            "wms_orthophoto_historical": historical,
            "atom_download_catalogue": atom,
        }
        available = sum(item["status"] == "AVAILABLE" for item in services.values())
        result = {
            "status": "AVAILABLE" if available == len(services) else "PARTIAL" if available else "UNAVAILABLE",
            "source_id": "ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",
            "source_owner": "Gobierno de Aragón / Instituto Geográfico de Aragón (IGEAR)",
            "services": services,
            "retrieved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "download_status": "CATALOGUE_ONLY",
            "notice": (
                "WCS capabilities and ATOM/WMS metadata only. The official ICEARAGON WCS advertises "
                "MDT 5 m and 20 m, aspect and slope coverages; ATOM entries identify downloadable "
                "datasets including terrain/LiDAR/orthophoto where listed. No raster or LAS/LAZ payload "
                "is downloaded by this discovery endpoint. Terrain is not snow-surface elevation."
            ),
            "served_from_cache": False,
        }
        _cache = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
        return result
