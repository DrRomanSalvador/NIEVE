"""OpenSkiData public resort-area geometry and source provenance."""
from __future__ import annotations
import asyncio, json, re, time
from typing import Any
import httpx
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/geospatial/openskidata", tags=["openskidata"])
METADATA_URL = "https://tiles.openskimap.org/metadata.json"
AREAS_URL = "https://tiles.openskimap.org/geojson/ski_areas.geojson"
CACHE_SECONDS = 86400
MAX_AREAS_BYTES = 40 * 1024 * 1024
_CACHE: tuple[float, dict[str, Any], dict[str, Any]] | None = None
_LOCK = asyncio.Lock()
_ALIASES = {"formigal": ("formigal",), "panticosa": ("panticosa",)}

def _norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()

def _contains_resort(properties: dict[str, Any], resort: str) -> bool:
    values = [_norm(v) for v in properties.values() if isinstance(v, (str, int, float))]
    return any(alias == value or alias in value for alias in _ALIASES[resort] for value in values)

async def _load():
    global _CACHE
    now = time.monotonic()
    if _CACHE and now - _CACHE[0] < CACHE_SECONDS:
        return _CACHE[1], _CACHE[2]
    async with _LOCK:
        now = time.monotonic()
        if _CACHE and now - _CACHE[0] < CACHE_SECONDS:
            return _CACHE[1], _CACHE[2]
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0), headers={"User-Agent":"NIEVE-geospatial/1.0 (OpenSkiData public dataset integration)"}, follow_redirects=True) as client:
                mr = await client.get(METADATA_URL); mr.raise_for_status(); metadata = mr.json()
                async with client.stream("GET", AREAS_URL) as response:
                    response.raise_for_status()
                    declared = int(response.headers.get("content-length", "0") or 0)
                    if declared > MAX_AREAS_BYTES:
                        raise HTTPException(503, "OpenSkiData ski-area GeoJSON exceeds the 40 MiB safety limit")
                    chunks = bytearray()
                    async for chunk in response.aiter_bytes():
                        chunks.extend(chunk)
                        if len(chunks) > MAX_AREAS_BYTES:
                            raise HTTPException(503, "OpenSkiData ski-area GeoJSON exceeds the 40 MiB safety limit")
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
    return {"status":"SUCCESS","source":"OpenSkiData / OpenSkiMap.org","dataset":"ski areas",
      "build_started_at":metadata.get("run",{}).get("startedAt"),"build_finished_at":metadata.get("run",{}).get("finishedAt"),
      "openstreetmap_data_timestamp":metadata.get("source",{}).get("openStreetMap",{}).get("dataTimestamp"),
      "feature_count":metadata.get("counts",{}).get("skiAreas"),"download_url":AREAS_URL,"license":"ODbL",
      "attribution":"Data from OpenSkiData / OpenSkiMap.org, © OpenStreetMap contributors (ODbL), Skimap.org, Who's On First, © Mapterhorn",
      "notice":"Community-derived resort area outlines; not operator-certified piste geometry.",
      "refresh_policy":"At most one automated download per day."}

@router.get("/areas/{resort}")
async def openskidata_resort_area(resort: str):
    resort = resort.casefold()
    if resort not in _ALIASES:
        raise HTTPException(422, "resort must be formigal or panticosa")
    metadata, dataset = await _load()
    features = [f for f in dataset["features"] if isinstance(f,dict) and isinstance(f.get("properties"),dict) and _contains_resort(f["properties"],resort)]
    return {"type":"FeatureCollection","status":"SUCCESS" if features else "EMPTY",
      "reason":None if features else f"No OpenSkiData ski-area feature matched {resort}; no geometry was fabricated.",
      "resort":resort,"features":features,"feature_count":len(features),"source":"OpenSkiData / OpenSkiMap.org",
      "source_build_finished_at":metadata.get("run",{}).get("finishedAt"),"license":"ODbL",
      "attribution":"Data from OpenSkiData / OpenSkiMap.org, © OpenStreetMap contributors (ODbL), Skimap.org, Who's On First, © Mapterhorn",
      "geometry_status":"COMMUNITY_RESORT_AREA_NOT_OFFICIAL_PISTE_GEOMETRY"}
