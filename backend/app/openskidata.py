"""OpenSkiData public ski-area outlines and dataset provenance.

This endpoint exposes community-derived resort polygons from OpenSkiData.
It does not claim that a resort polygon is an individual piste geometry.
Individual piste lines remain sourced from OpenStreetMap/Overpass until the
OpenSkiData runs dataset can be safely filtered and ingested by resort.
"""
from __future__ import annotations

import asyncio
import re
import time
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/geospatial/openskidata", tags=["openskidata"])
METADATA_URL = "https://tiles.openskimap.org/metadata.json"
AREAS_URL = "https://tiles.openskimap.org/geojson/ski_areas.geojson"
CACHE_SECONDS = 24 * 60 * 60
MAX_AREAS_BYTES = 40 * 1024 * 1024
_CACHE: tuple[float, dict[str, Any], dict[str, Any]] | None = None
_LOCK = asyncio.Lock()
_ALIASES = {
    "formigal": ("formigal", "formigal panticosa"),
    "panticosa": ("panticosa", "panticosa formigal"),
}


def _norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def _contains_resort(properties: dict[str, Any], resort: str) -> bool:
    aliases = _ALIASES[resort]
    values = [_norm(v) for v in properties.values() if isinstance(v, (str, int, float))]
    return any(alias == value or alias in value for alias in aliases for value in values)


async def _load() -> tuple[dict[str, Any], dict[str, Any]]:
    global _CACHE
    now = time.monotonic()
    if _CACHE and now - _CACHE[0] < CACHE_SECONDS:
        return _CACHE[1], _CACHE[2]
    async with _LOCK:
        now = time.monotonic()
        if _CACHE and now - _CACHE[0] < CACHE_SECONDS:
            return _CACHE[1], _CACHE[2]
        timeout = httpx.Timeout(60.0, connect=10.0)
        headers = {"User-Agent": "NIEVE-geospatial/1.0 (OpenSkiData public dataset integration)"}
        try:
            async with httpx.AsyncClient(timeout=timeout, headers=headers, follow_redirects=True) as client:
                metadata_response = await client.get(METADATA_URL)
                metadata_response.raise_for_status()
                metadata = metadata_response.json()
                async with client.stream("GET", AREAS_URL) as response:
                    response.raise_for_status()
                    declared = int(response.headers.get("content-length", "0") or 0)
                    if declared and declared > MAX_AREAS_BYTES:
                        raise HTTPException(503, "OpenSkiData ski-area GeoJSON exceeds the configured 40 MB safety limit")
                    chunks = bytearray()
                    async for chunk in response.aiter_bytes():
                        chunks.extend(chunk)
                        if len(chunks) > MAX_AREAS_BYTES:
                            raise HTTPException(503, "OpenSkiData ski-area GeoJSON exceeds the configured 40 MB safety limit")
            import json
            areas = json.loads(chunks)
            if areas.get("type") != "FeatureCollection" or not isinstance(areas.get("features"), list):
                raise ValueError("unexpected OpenSkiData GeoJSON schema")
        except HTTPException:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise HTTPException(503, f"OpenSkiData unavailable or invalid: {type(exc).__name__}") from exc
        _CACHE = (time.monotonic(), metadata, areas)
        return metadata, areas


@router.get("/status")
async def openskidata_status():
    metadata, _ = await _load()
    return {
        "status": "SUCCESS",
        "source": "OpenSkiData / OpenSkiMap.org",
        "dataset": "ski areas",
        "build_started_at": metadata.get("run", {}).get("startedAt"),
        "build_finished_at": metadata.get("run", {}).get("finishedAt"),
        "openstreetmap_data_timestamp": metadata.get("source", {}).get("openStreetMap", {}).get("dataTimestamp"),
        "feature_count": metadata.get("counts", {}).get("skiAreas"),
        "download_url": AREAS_URL,
        "license": "ODbL",
        "attribution": "Data from OpenSkiData / OpenSkiMap.org, © OpenStreetMap contributors (ODbL), Skimap.org, Who's On First, © Mapterhorn",
        "notice": "Community-derived resort area outlines; not operator-certified piste geometry.",
        "refresh_policy": "At most one automated download per day.",
    }


@router.get("/areas/{resort}")
async def openskidata_resort_area(resort: str):
    resort = resort.casefold()
    if resort not in _ALIASES:
        raise HTTPException(422, "resort must be formigal or panticosa")
    metadata, dataset = await _load()
    features = [
        feature for feature in dataset["features"]
        if isinstance(feature, dict)
        and isinstance(feature.get("properties"), dict)
        and _contains_resort(feature["properties"], resort)
    ]
    return {
        "type": "FeatureCollection",
        "status": "SUCCESS" if features else "EMPTY",
        "reason": None if features else f"No OpenSkiData ski-area feature matched {resort}; no geometry was fabricated.",
        "resort": resort,
        "features": features,
        "feature_count": len(features),
        "source": "OpenSkiData / OpenSkiMap.org",
        "source_build_finished_at": metadata.get("run", {}).get("finishedAt"),
        "license": "ODbL",
        "attribution": "Data from OpenSkiData / OpenSkiMap.org, © OpenStreetMap contributors (ODbL), Skimap.org, Who's On First, © Mapterhorn",
        "geometry_status": "COMMUNITY_RESORT_AREA_NOT_OFFICIAL_PISTE_GEOMETRY",
    }
