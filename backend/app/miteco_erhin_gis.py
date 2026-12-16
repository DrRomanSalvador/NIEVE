"""Read-only discovery of official MITECO ERHIN snow-network WMS layers."""
from __future__ import annotations

import asyncio
import copy
import json
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
from datetime import datetime, timezone

import httpx
import ssl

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



import io
import hashlib
import math
import re
import unicodedata
import zipfile
from urllib.robotparser import RobotFileParser

MAX_GML_ZIP_BYTES = 5 * 1024 * 1024
MAX_GML_MEMBER_BYTES = 5 * 1024 * 1024
MAX_GML_FEATURES = 5000
_GML_CACHE: tuple[float, dict] | None = None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_erhin_gml_zip(payload: bytes, *, source_url: str, dataset: str) -> dict:
    if not payload or len(payload) > MAX_GML_ZIP_BYTES:
        raise ValueError("erhin_gml_archive_size_invalid")
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except zipfile.BadZipFile as exc:
        raise ValueError("erhin_gml_archive_invalid_zip") from exc
    members = [name for name in archive.namelist() if name.casefold().endswith((".gml", ".xml"))]
    if not members:
        raise ValueError("erhin_gml_archive_has_no_gml_member")
    features = []
    crs_values = set()
    for member_name in members:
        info = archive.getinfo(member_name)
        if info.file_size > MAX_GML_MEMBER_BYTES:
            raise ValueError("erhin_gml_member_oversized")
        xml_bytes = archive.read(member_name)
        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError as exc:
            raise ValueError("erhin_gml_member_invalid_xml") from exc
        root_srs = root.attrib.get("srsName")
        if root_srs:
            crs_values.add(root_srs)
        containers = [
            element for element in root.iter()
            if _local_name(element.tag) in {"featureMember", "member"}
        ]
        if not containers:
            containers = [root]
        for container in containers:
            children = list(container)
            if not children:
                continue
            feature = children[0]
            geometry = None
            for element in feature.iter():
                local = _local_name(element.tag)
                if local in {"Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon"}:
                    geometry = element
                    break
            if geometry is None:
                continue
            geometry_type = _local_name(geometry.tag)
            coordinate_element = next((
                element for element in geometry.iter()
                if _local_name(element.tag) in {"pos", "posList", "coordinates"}
            ), None)
            if coordinate_element is None or not (coordinate_element.text or "").strip():
                continue
            srs_name = coordinate_element.attrib.get("srsName") or geometry.attrib.get("srsName") or root_srs
            if srs_name:
                crs_values.add(srs_name)
            raw = (coordinate_element.text or "").replace(",", " ").split()
            try:
                values = [float(value) for value in raw]
            except ValueError:
                continue
            dimension = int(coordinate_element.attrib.get("srsDimension") or geometry.attrib.get("srsDimension") or 2)
            if dimension < 2 or len(values) < dimension:
                continue
            tuples = [values[index:index + dimension] for index in range(0, len(values) - dimension + 1, dimension)]
            if not tuples:
                continue
            properties = {}
            geometry_ids = {id(item) for item in geometry.iter()}
            for child in list(feature):
                if id(child) in geometry_ids or _local_name(child.tag) in {"boundedBy"}:
                    continue
                if any(_local_name(item.tag) in {"Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon"}
                       for item in child.iter()):
                    continue
                value = " ".join(" ".join(child.itertext()).split())
                if value:
                    properties[_local_name(child.tag)] = value[:512]
            feature_id = feature.attrib.get("{http://www.opengis.net/gml/3.2}id") or feature.attrib.get("fid")
            if geometry_type in {"Point", "MultiPoint"}:
                geometry_payload = {"type": geometry_type, "coordinates_native": tuples[:100], "crs": srs_name}
            else:
                axes = list(zip(*[point[:2] for point in tuples]))
                geometry_payload = {
                    "type": geometry_type,
                    "bbox_native": [min(axes[0]), min(axes[1]), max(axes[0]), max(axes[1])],
                    "coordinate_count": len(tuples),
                    "crs": srs_name,
                }
            features.append({
                "feature_id": feature_id,
                "feature_type": _local_name(feature.tag),
                "geometry": geometry_payload,
                "properties": properties,
            })
            if len(features) >= MAX_GML_FEATURES:
                break
        if len(features) >= MAX_GML_FEATURES:
            break
    if not features:
        raise ValueError("erhin_gml_archive_contains_no_valid_geometries")
    return {
        "dataset": dataset,
        "source_url": source_url,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "archive_bytes": len(payload),
        "gml_members": members,
        "feature_count": len(features),
        "crs": sorted(crs_values),
        "features": features,
        "measurement_semantics": "OFFICIAL_ERHIN_GIS_INVENTORY_ONLY_NOT_SNOW_MEASUREMENTS",
        "attribution": "© Ministerio para la Transición Ecológica y el Reto Demográfico",
    }


async def fetch_miteco_erhin_gis_inventory(*, force_refresh: bool = False) -> dict:
    global _GML_CACHE
    now = time.monotonic()
    if not force_refresh and _GML_CACHE and now < _GML_CACHE[0]:
        result = copy.deepcopy(_GML_CACHE[1])
        result["served_from_cache"] = True
        return result
    async with httpx.AsyncClient(
        timeout=TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (MITECO public ERHIN GIS)"},
        verify=ssl.create_default_context(),
    ) as client:
        try:
            robots_response = await client.get("https://gis.miteco.gob.es/robots.txt")
            robots_response.raise_for_status()
        except httpx.HTTPError:
            return {
                "status": "ROBOTS_UNVERIFIED",
                "datasets": [],
                "notice": "MITECO GIS robots.txt could not be verified; no GML downloads were attempted.",
            }
        robots = RobotFileParser()
        robots.parse(robots_response.text.splitlines())

        async def fetch_one(item: dict) -> dict:
            if item.get("format") != "GML INSPIRE":
                return {"dataset": item["dataset"], "status": "SKIPPED_NON_GML"}
            parsed = urlparse(item["url"])
            if parsed.scheme != "https" or parsed.hostname != "gis.miteco.gob.es":
                return {"dataset": item["dataset"], "status": "REJECTED_URL"}
            if not robots.can_fetch("NivoFusion-Pyrenees/0.6.1", item["url"]):
                return {"dataset": item["dataset"], "status": "ROBOTS_DISALLOW"}
            try:
                response = await client.get(item["url"])
                response.raise_for_status()
                if response.url.host not in {"gis.miteco.gob.es", "www.miteco.gob.es", "origin.miteco.gob.es"}:
                    return {"dataset": item["dataset"], "status": "REDIRECT_HOST_REJECTED"}
                return parse_erhin_gml_zip(response.content, source_url=str(response.url), dataset=item["dataset"])
            except (httpx.HTTPError, ValueError, zipfile.BadZipFile) as exc:
                return {"dataset": item["dataset"], "status": "UNPARSED", "error_code": type(exc).__name__}

        gml_items = [item for item in OFFICIAL_DOWNLOADS if item.get("format") == "GML INSPIRE"]
        datasets = await asyncio.gather(*(fetch_one(item) for item in gml_items))
    parsed_count = sum(item.get("feature_count", 0) > 0 for item in datasets)
    blocked_count = sum(item.get("status") in {"ROBOTS_DISALLOW", "ROBOTS_UNVERIFIED"} for item in datasets)
    result = {
        "status": "AVAILABLE" if parsed_count == len(gml_items) else ("PARTIAL" if parsed_count else "UNAVAILABLE"),
        "source_id": "MITECO_ERHIN_GIS",
        "datasets_discovered": len(gml_items),
        "datasets_parsed": parsed_count,
        "datasets_blocked_by_robots": blocked_count,
        "datasets": datasets,
        "notice": "Official MITECO ERHIN GML inventories are downloaded only after robots.txt approval. Features are geographic inventory, not snow-depth observations. MITECO permits free use with attribution: © Ministerio para la Transición Ecológica y el Reto Demográfico.",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "served_from_cache": False,
    }
    _GML_CACHE = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
    return result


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
            "queryable": element.attrib.get("queryable") in {"1", "true", "TRUE"},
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
                                     headers={"User-Agent":"NivoFusion-Pyrenees/0.6.1 (MITECO public ERHIN GIS)"},
                                     verify=ssl.create_default_context()) as client:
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


async def fetch_miteco_erhin_wms_feature_info(points: list[dict], *, service_id: str = "telenivometers") -> dict:
    """Targeted read-only WMS GetFeatureInfo sampling around known ERHIN station points.

    This samples a 3x3 pixel grid inside a small search window around each published
    station coordinate. It is not a bulk crawl, fuzzy join, or snow measurement feed.
    EPSG:4326 axis order in WMS 1.3.0 is latitude, longitude.
    """
    if not isinstance(points, list):
        raise ValueError("erhin_wms_points_must_be_list")
    catalogue = await fetch_miteco_erhin_wms_layers()
    service = next((item for item in catalogue.get("services", [])
                    if item.get("service_id") == service_id), None)
    if not service or service.get("status") != "AVAILABLE":
        return {"status": "WMS_SERVICE_UNAVAILABLE", "results": []}
    layer = next((item for item in service.get("layers", []) if item.get("queryable")), None)
    if not layer:
        return {"status": "LAYER_NOT_QUERYABLE", "service_url": service.get("url"), "results": []}
    advertised_crs = layer.get("crs", [])
    if "CRS:84" in advertised_crs:
        request_crs, axis_order = "CRS:84", "longitude_latitude"
    elif "EPSG:4258" in advertised_crs:
        request_crs, axis_order = "EPSG:4258", "latitude_longitude"
    elif "EPSG:4326" in advertised_crs:
        request_crs, axis_order = "EPSG:4326", "latitude_longitude"
    else:
        return {
            "status": "LAYER_HAS_NO_SUPPORTED_CRS",
            "service_url": service.get("url"),
            "advertised_crs": advertised_crs,
            "results": [],
        }
    service_url = service.get("url")
    results = []
    pixel_positions = (25, 50, 75)
    async with httpx.AsyncClient(
        timeout=TIMEOUT, follow_redirects=True,
        headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (MITECO published ERHIN WMS GetFeatureInfo)"},
        verify=ssl.create_default_context(),
    ) as client:
        for point in points:
            station_id = str(point.get("id") or point.get("station_id") or "")
            latitude = float(point["lat"] if "lat" in point else point["latitude"])
            longitude = float(point["lon"] if "lon" in point else point["longitude"])
            if not math.isfinite(latitude) or not -90 <= latitude <= 90:
                raise ValueError("erhin_wms_latitude_out_of_range")
            if not math.isfinite(longitude) or not -180 <= longitude <= 180:
                raise ValueError("erhin_wms_longitude_out_of_range")
            delta = 0.02
            if axis_order == "longitude_latitude":
                bbox = [longitude - delta, latitude - delta, longitude + delta, latitude + delta]
            else:
                bbox = [latitude - delta, longitude - delta, latitude + delta, longitude + delta]
            unique_features = {}
            queries = []
            for pixel_j in pixel_positions:
                for pixel_i in pixel_positions:
                    params = {
                        "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetFeatureInfo",
                        "LAYERS": layer["name"], "QUERY_LAYERS": layer["name"],
                        "STYLES": "", "CRS": request_crs,
                        "BBOX": ",".join(str(value) for value in bbox),
                        "WIDTH": "101", "HEIGHT": "101", "I": str(pixel_i), "J": str(pixel_j),
                        "INFO_FORMAT": "application/json", "FEATURE_COUNT": "10",
                    }
                    query = {"i": pixel_i, "j": pixel_j}
                    try:
                        response = await client.get(service_url, params=params)
                        response.raise_for_status()
                        query["http_status"] = response.status_code
                        payload = response.json()
                        features = payload.get("features", []) if isinstance(payload, dict) else []
                        query["feature_count"] = len(features)
                        for feature in features:
                            identity = feature.get("id") or json.dumps(
                                feature.get("properties", feature), sort_keys=True, ensure_ascii=False,
                            )
                            unique_features[identity] = feature
                        query["status"] = "FEATURES_RETURNED" if features else "NO_FEATURE_AT_PIXEL"
                    except (httpx.HTTPError, ValueError) as exc:
                        query["status"] = "REQUEST_FAILED"
                        query["error_type"] = type(exc).__name__
                        query["detail"] = str(exc)[:300]
                    queries.append(query)
            features = list(unique_features.values())
            results.append({
                "station_id": station_id,
                "service_id": service_id,
                "station_coordinates": {"latitude": latitude, "longitude": longitude},
                "wms_layer": layer["name"],
                "request_crs": request_crs,
                "bbox_axis_order": axis_order,
                "bbox": bbox,
                "search_window_degrees": 2 * delta,
                "query_count": len(queries),
                "queries": queries,
                "feature_count": len(features),
                "features": features,
                "status": "FEATURES_RETURNED_IN_SEARCH_WINDOW" if features else "NO_FEATURE_IN_SEARCH_WINDOW",
            })
    return {
        "status": "QUERIED",
        "source_id": "MITECO_ERHIN_GIS",
        "service_id": service_id,
        "service_url": service_url,
        "layer": layer["name"],
        "request_crs": request_crs,
        "axis_order": axis_order,
        "results": results,
        "notice": "Targeted WMS feature-info samples are candidate inventory features only; no fuzzy spatial join or snow-measurement inference is performed.",
    }


def _normalise_erhin_label(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value)).casefold()
    return "".join(char for char in text if char.isalnum())


def _erhin_code_candidates(properties: dict) -> set[str]:
    codes = set()
    for key, value in properties.items():
        normal_key = _normalise_erhin_label(key)
        if not any(token in normal_key for token in (
            "codigo", "codigopertiga", "codigopunto", "codestacion", "stationcode",
        )):
            continue
        text = str(value).strip()
        if re.fullmatch(r"\d{4}", text):
            codes.add(text)
    return codes


def _erhin_name_candidates(properties: dict) -> set[str]:
    names = set()
    for key, value in properties.items():
        normal_key = _normalise_erhin_label(key)
        if not any(token in normal_key for token in (
            "nombre", "name", "toponimo", "denominacion",
        )):
            continue
        normal_value = _normalise_erhin_label(value)
        if normal_value:
            names.add(normal_value)
    return names


def join_erhin_field_campaigns_to_gis(
    field_campaign: dict, gis_inventory: dict,
) -> dict:
    """Join 2013/14 measured snow-stake rows to official ERHIN point inventory.

    Only exact station-code matches are authoritative. Exact normalized name
    matches are a fallback only where the source row has no name-conflict flag
    and the match is unique. No nearest-neighbour or fuzzy spatial matching.
    """
    if not isinstance(field_campaign, dict) or not isinstance(gis_inventory, dict):
        raise ValueError("erhin_field_and_gis_payloads_must_be_objects")
    campaigns = field_campaign.get("campaigns")
    datasets = gis_inventory.get("datasets")
    if not isinstance(campaigns, list) or not isinstance(datasets, list):
        raise ValueError("erhin_field_or_gis_dataset_schema_invalid")

    def expected_dataset(observation):
        instrument = _normalise_erhin_label(observation.get("instrument", ""))
        return "ERHIN telenivometers" if "telenivometro" in instrument else "ERHIN snow stakes"

    joined = []
    for campaign in campaigns:
        for observation in campaign.get("observations", []):
            if not isinstance(observation, dict):
                continue
            station_code = str(observation.get("station_code") or "").strip()
            dataset_name = expected_dataset(observation)
            features = []
            for dataset in datasets:
                if not isinstance(dataset, dict) or dataset.get("dataset") != dataset_name:
                    continue
                features.extend(dataset.get("features") or [])
            code_matches = [
                feature for feature in features
                if station_code and station_code in _erhin_code_candidates(feature.get("properties") or {})
            ]
            match_method = "EXACT_STATION_CODE"
            matches = code_matches
            if not matches and not observation.get("name_conflict"):
                station_name = _normalise_erhin_label(observation.get("station_name", ""))
                if station_name:
                    matches = [
                        feature for feature in features
                        if station_name in _erhin_name_candidates(feature.get("properties") or {})
                    ]
                    match_method = "EXACT_NORMALISED_NAME"
            if len(matches) == 1:
                selected = matches[0]
                geometry = selected.get("geometry") or {}
                coordinates = geometry.get("coordinates_native") or []
                crs = geometry.get("crs")
                if geometry.get("type") != "Point" or len(coordinates) != 1 or len(coordinates[0]) < 2 or not crs:
                    match_status = "MATCHED_FEATURE_GEOMETRY_NOT_SINGLE_POINT"
                    coordinates_wgs84 = None
                else:
                    try:
                        from pyproj import CRS, Transformer
                        from pyproj.exceptions import ProjError
                    except ImportError as exc:
                        raise RuntimeError("pyproj_required_for_erhin_georeferencing") from exc
                    try:
                        source_crs = CRS.from_user_input(crs)
                        x, y = float(coordinates[0][0]), float(coordinates[0][1])
                        if not math.isfinite(x) or not math.isfinite(y):
                            raise ValueError("erhin_gis_coordinate_non_finite")
                        transformer = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)
                        longitude, latitude = transformer.transform(x, y)
                        if not math.isfinite(longitude) or not math.isfinite(latitude):
                            raise ValueError("erhin_gis_coordinate_non_finite")
                        if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
                            raise ValueError("erhin_gis_coordinate_out_of_range")
                        coordinates_wgs84 = {"longitude": float(longitude), "latitude": float(latitude)}
                        match_status = "MATCHED"
                    except (ProjError, ValueError, TypeError, OverflowError):
                        coordinates_wgs84 = None
                        match_status = "MATCHED_CRS_OR_COORDINATE_UNRESOLVED"
                feature_id = selected.get("feature_id")
            elif len(matches) > 1:
                match_status = "AMBIGUOUS_MATCH"
                coordinates_wgs84 = None
                feature_id = None
            else:
                match_status = "NO_EXACT_MATCH"
                coordinates_wgs84 = None
                feature_id = None

            measured = observation.get("observation_status") == "MEASURED"
            has_quality_flag = bool(observation.get("quality_flag") or observation.get("name_conflict"))
            depth = observation.get("snow_depth_cm")
            depth_valid = isinstance(depth, (int, float)) and not isinstance(depth, bool) and math.isfinite(float(depth)) and depth >= 0
            eligible = (
                match_status == "MATCHED" and measured and depth_valid and not has_quality_flag
            )
            joined.append({
                **observation,
                "campaign_id": campaign.get("campaign_id"),
                "measured_at": campaign.get("measured_at"),
                "gis_dataset": dataset_name,
                "gis_feature_id": feature_id,
                "spatial_match_method": match_method if match_status.startswith("MATCHED") else None,
                "spatial_match_status": match_status,
                "coordinates_wgs84": coordinates_wgs84,
                "eligible_for_independent_point_validation": eligible,
                "validation_exclusion_reason": (
                    None if eligible else
                    "GIS_POINT_NOT_MATCHED" if match_status != "MATCHED" else
                    "FIELD_ROW_NOT_MEASURED" if not measured else
                    "SNOW_DEPTH_MISSING_OR_INVALID" if not depth_valid else
                    "SOURCE_QUALITY_FLAG_REQUIRES_REVIEW"
                ),
            })

    matched = sum(item["spatial_match_status"] == "MATCHED" for item in joined)
    eligible = sum(item["eligible_for_independent_point_validation"] for item in joined)
    return {
        "status": "AVAILABLE" if matched else "NO_EXACT_SPATIAL_MATCHES",
        "source_id": "MITECO_ERHIN_FIELD_CAMPAIGN_2013_2014_GEOREFERENCED",
        "field_source_id": field_campaign.get("source_id"),
        "field_source_status": field_campaign.get("source_status"),
        "field_source_urls": field_campaign.get("source_urls", []),
        "gis_source_id": gis_inventory.get("source_id"),
        "gis_inventory_status": gis_inventory.get("status"),
        "gis_retrieved_at_utc": gis_inventory.get("retrieved_at_utc"),
        "observations_count": len(joined),
        "matched_point_count": matched,
        "eligible_independent_point_validation_count": eligible,
        "unmatched_or_excluded_count": len(joined)-eligible,
        "spatial_support": "Exact station-code match; unique exact normalized station-name fallback only when no name-conflict flag. No nearest or fuzzy join.",
        "license_status": "FIELD_REPORT_AND_GIS_COMMERCIAL_REUSE_REVIEW_REQUIRED",
        "observations": joined,
        "notice": (
            "Historical field snow-depth measurements are not resort-wide or piste-level data. "
            "Only exact georeferenced point matches without source quality flags are marked as "
            "independent point-validation candidates. This does not constitute a calibrated "
            "time-series dataset or authorize commercial redistribution."
        ),
    }
