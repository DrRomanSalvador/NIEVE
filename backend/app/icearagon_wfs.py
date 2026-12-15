"""Read-only WFS discovery and retrieval for official Aragón ski-resort GIS."""
from __future__ import annotations

import asyncio
import copy
import json
import time
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any

import httpx

WFS_URL = "https://icearagon.aragon.es/Visor2D"
TIMEOUT = httpx.Timeout(15.0, connect=5.0)
MAX_CAPABILITIES_BYTES = 5 * 1024 * 1024
MAX_FEATURE_BYTES = 10 * 1024 * 1024
MAX_FEATURES = 5000
CACHE_TTL_SECONDS = 21600
_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_lock = asyncio.Lock()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_icearagon_wfs_capabilities(xml_bytes: bytes) -> list[dict[str, str | None]]:
    if not xml_bytes or len(xml_bytes) > MAX_CAPABILITIES_BYTES:
        raise ValueError("icearagon_wfs_capabilities_empty_or_oversized")
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError("icearagon_wfs_capabilities_invalid_xml") from exc
    feature_types = []
    for element in root.iter():
        if _local_name(element.tag) != "FeatureType":
            continue
        item: dict[str, str | None] = {"name": None, "title": None, "default_crs": None}
        for child in list(element):
            key = _local_name(child.tag)
            if key == "Name":
                item["name"] = (child.text or "").strip()
            elif key == "Title":
                item["title"] = (child.text or "").strip()
            elif key in {"DefaultCRS", "DefaultSRS", "SRS"}:
                item["default_crs"] = (child.text or "").strip()
        if item["name"]:
            feature_types.append(item)
    return feature_types


def parse_icearagon_ski_station_geojson(payload_bytes: bytes, feature_type: dict[str, str | None]) -> dict[str, Any]:
    if not payload_bytes or len(payload_bytes) > MAX_FEATURE_BYTES:
        raise ValueError("icearagon_wfs_feature_response_empty_or_oversized")
    try:
        payload = json.loads(payload_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("icearagon_wfs_feature_response_invalid_json") from exc
    if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
        raise ValueError("icearagon_wfs_response_not_feature_collection")
    features = payload["features"]
    if len(features) > MAX_FEATURES:
        raise ValueError("icearagon_wfs_feature_count_exceeded")
    for feature in features:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError("icearagon_wfs_feature_invalid")
    return {
        "status": "AVAILABLE",
        "source_id": "ICEARAGON_OMA_SKISTATIONS",
        "source_owner": "Gobierno de Aragón / IGEAR / Observatorio de la Montaña de Aragón",
        "source_url": WFS_URL,
        "dataset_id": "OMA_Estaciones_esqui",
        "dataset_date": "2025-01",
        "feature_type": feature_type["name"],
        "feature_title": feature_type.get("title"),
        "source_crs": feature_type.get("default_crs"),
        "features_count": len(features),
        "features": features,
        "license_status": "OFFICIAL_PUBLIC_ACCESS_REUSE_TERMS_TO_VALIDATE",
        "commercial_use_permitted": False,
        "notice": "Official ski-resort inventory only. It is not an individual piste/lift GIS. Geometries are returned in the source CRS without transformation.",
    }


async def discover_icearagon_wfs_feature_types(*, force_refresh: bool = False) -> dict[str, Any]:
    """Discover all public WFS layers and flag ski-related names for human verification."""
    now = time.monotonic()
    cached = _cache.get("feature_type_catalogue")
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get("feature_type_catalogue")
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        try:
            async with httpx.AsyncClient(
                timeout=TIMEOUT,
                follow_redirects=True,
                headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public ICEARAGON WFS catalogue)"},
            ) as client:
                response = await client.get(
                    WFS_URL,
                    params={"service": "WFS", "request": "GetCapabilities", "version": "2.0.0"},
                )
                response.raise_for_status()
            feature_types = parse_icearagon_wfs_capabilities(response.content)
            terms = ("pista", "remonte", "estacion de esqui", "estaciones de esqui",
                     "esqui", "ski", "nieve", "telesilla", "telecabina", "teleferico")
            candidates = []
            for item in feature_types:
                label = f"{item.get('name') or ''} {item.get('title') or ''}".casefold()
                label = "".join(
                    char for char in unicodedata.normalize("NFD", label)
                    if unicodedata.category(char) != "Mn"
                )
                matched = [term for term in terms if term in label]
                if matched:
                    candidates.append({
                        **item,
                        "candidate_match_terms": matched,
                        "classification": "CANDIDATE_REQUIRES_SCHEMA_AND_GEOMETRY_REVIEW",
                    })
            result = {
                "status": "AVAILABLE",
                "source_id": "ICEARAGON_WFS_CATALOGUE",
                "source_owner": "Gobierno de Aragón / IGEAR",
                "source_url": WFS_URL,
                "feature_types_count": len(feature_types),
                "ski_related_candidates_count": len(candidates),
                "feature_types": feature_types,
                "ski_related_candidates": candidates,
                "notice": (
                    "GetCapabilities names are discovery metadata only. A matching title does not prove "
                    "that a layer contains ski pistes, lifts or operational data. Each candidate requires "
                    "DescribeFeatureType, feature retrieval, CRS/geometry validation and dataset licence review."
                ),
                "retrieved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "served_from_cache": False,
            }
            _cache["feature_type_catalogue"] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
            return result
        except (httpx.HTTPError, ValueError, ET.ParseError) as exc:
            return {
                "status": "UNAVAILABLE",
                "source_id": "ICEARAGON_WFS_CATALOGUE",
                "source_url": WFS_URL,
                "feature_types": [],
                "ski_related_candidates": [],
                "error_code": type(exc).__name__,
                "notice": "WFS capabilities could not be verified; no feature types are inferred.",
            }


async def fetch_icearagon_ski_stations(*, force_refresh: bool = False) -> dict[str, Any]:
    now = time.monotonic()
    cached = _cache.get("ski_stations")
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get("ski_stations")
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                         headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public ICEARAGON WFS)"}) as client:
                caps_response = await client.get(WFS_URL, params={"service": "WFS", "request": "GetCapabilities", "version": "2.0.0"})
                caps_response.raise_for_status()
                feature_types = parse_icearagon_wfs_capabilities(caps_response.content)
                matches = [item for item in feature_types if item["name"].split(":")[-1].casefold() == "oma_estaciones_esqui"]
                if not matches:
                    return {
                        "status": "UNAVAILABLE", "source_id": "ICEARAGON_OMA_SKISTATIONS",
                        "source_url": WFS_URL, "features": [],
                        "reason": "OMA_Estaciones_esqui_feature_type_not_found_in_capabilities",
                    }
                feature_type = matches[0]
                feature_response = await client.get(WFS_URL, params={
                    "service": "WFS", "request": "GetFeature", "version": "2.0.0",
                    "typeNames": feature_type["name"], "outputFormat": "application/json",
                    "srsName": feature_type.get("default_crs") or "EPSG:25830", "count": MAX_FEATURES,
                })
                feature_response.raise_for_status()
            payload = parse_icearagon_ski_station_geojson(feature_response.content, feature_type)
            payload["retrieved_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            payload["served_from_cache"] = False
            _cache["ski_stations"] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(payload))
            return payload
        except (httpx.HTTPError, ValueError, ET.ParseError) as exc:
            return {
                "status": "UNAVAILABLE", "source_id": "ICEARAGON_OMA_SKISTATIONS",
                "source_url": WFS_URL, "features": [],
                "error_code": type(exc).__name__,
                "notice": "Public WFS discovery or retrieval failed; no GIS features are synthesized.",
            }
