"""Public CDSE OData catalogue search for CLMS HR-WSI snow products.

This adapter discovers product metadata only. Downloading raster payloads requires
a CDSE account/token and is deliberately not attempted here.
"""
from __future__ import annotations

import asyncio
import copy
import math
import time
from datetime import date, datetime, timezone
from urllib.parse import urlparse

import httpx

CATALOGUE_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
CATALOGUE_HOST = "catalogue.dataspace.copernicus.eu"
CSV_CATALOGUE_URL = "https://api.csv.dataspace.copernicus.eu/odata/v1/Csvs"
CSV_CATALOGUE_HOST = "api.csv.dataspace.copernicus.eu"
TIMEOUT = httpx.Timeout(25.0, connect=8.0)
PAGE_SIZE = 100
MAX_PAGES = 10
MAX_RESULTS = PAGE_SIZE * MAX_PAGES
CACHE_TTL_SECONDS = 3600
MIN_DATE = date(2016, 9, 1)
PRODUCTS = {
    "FSC": {
        "name": "Fractional Snow Cover",
        "dataset_id": "clms_wsi_fractional-snow-cover_europe_utm_20m_daily_v2",
        "resolution_m": 20,
        "sensor": "Sentinel-2",
        "semantics": "SATELLITE_FRACTIONAL_SNOW_COVER",
    },
    "GFSC": {
        "name": "Gap-filled Fractional Snow Cover",
        "dataset_id": "clms_wsi_gap-filled-fractional-snow-cover_europe_utm_60m_daily_v1",
        "resolution_m": 60,
        "sensor": "Sentinel-1 and Sentinel-2",
        "semantics": "SATELLITE_GAP_FILLED_SNOW_COVER",
    },
    "SWS": {
        "name": "SAR Wet Snow",
        "dataset_id": "clms_wsi_sar-wet-snow_europe_utm_60m_daily_v2",
        "resolution_m": 60,
        "sensor": "Sentinel-1",
        "semantics": "SATELLITE_WET_SNOW_CLASSIFICATION",
    },
    "WDS": {
        "name": "Wet/Dry Snow",
        "dataset_id": "clms_wsi_wet-dry-snow_europe_utm_60m_daily_v2",
        "resolution_m": 60,
        "sensor": "Sentinel-1 and Sentinel-2",
        "semantics": "SATELLITE_WET_DRY_SNOW_CLASSIFICATION",
    },
    "SPS2": {
        "name": "Snow Phenology Sentinel-2",
        "dataset_id": "clms_wsi_snow-phenology-s2_europe_utm_20m_yearly_v1",
        "resolution_m": 20,
        "sensor": "Sentinel-2",
        "semantics": "SATELLITE_ANNUAL_SNOW_PHENOLOGY",
    },
    "SPS1S2": {
        "name": "Snow Phenology Sentinel-1 and Sentinel-2",
        "dataset_id": "clms_wsi_snow-phenology-s1-s2_europe_utm_60m_yearly_v1",
        "resolution_m": 60,
        "sensor": "Sentinel-1 and Sentinel-2",
        "semantics": "SATELLITE_ANNUAL_SNOW_PHENOLOGY",
    },
    "CC": {
        "name": "Cloud Classification",
        "dataset_id": "clms_wsi_cloud-classification_europe_utm_20m_daily_v1",
        "resolution_m": 20,
        "sensor": "Sentinel-2",
        "semantics": "SATELLITE_CLOUD_QUALITY_MASK",
    },
}
_cache: dict[str, tuple[float, dict]] = {}
_csv_cache: dict[str, tuple[float, dict]] = {}
_lock = asyncio.Lock()


def validate_clms_query(
    west: float, south: float, east: float, north: float,
    start_date: str, end_date: str, product_types: str,
) -> tuple[str, str, list[str]]:
    bounds = (west, south, east, north)
    if not all(math.isfinite(value) for value in bounds):
        raise ValueError("bbox_coordinates_must_be_finite")
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("bbox_must_be_valid_wgs84_lon_lat")
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except ValueError as exc:
        raise ValueError("dates_must_use_iso_yyyy_mm_dd") from exc
    if start < MIN_DATE:
        raise ValueError("clms_hr_wsi_archive_starts_2016_09_01")
    if end < start:
        raise ValueError("end_date_must_not_precede_start_date")
    if (end - start).days > 4000:
        raise ValueError("date_range_exceeds_supported_clms_archive_window")
    selected = [value.strip().upper() for value in product_types.split(",") if value.strip()]
    if not selected or len(selected) != len(set(selected)):
        raise ValueError("product_types_must_be_nonempty_and_unique")
    unknown = sorted(set(selected) - set(PRODUCTS))
    if unknown:
        raise ValueError("unsupported_clms_product_types:" + ",".join(unknown))
    return start.isoformat(), end.isoformat(), selected


def build_clms_odata_params(
    west: float, south: float, east: float, north: float,
    start_date: str, end_date: str, product_types: list[str],
) -> dict[str, str | int]:
    polygon = (
        f"POLYGON(({west} {south},{west} {north},{east} {north},"
        f"{east} {south},{west} {south}))"
    )
    ids = [PRODUCTS[item]["dataset_id"] for item in product_types]
    dataset_filter = " or ".join(
        f"att/OData.CSC.StringAttribute/Value eq '{dataset_id}'" for dataset_id in ids
    )
    filter_value = (
        "Attributes/OData.CSC.StringAttribute/any(att:att/Name eq 'datasetIdentifier' and "
        f"({dataset_filter})) and "
        f"OData.CSC.Intersects(area=geography'SRID=4326;{polygon}') and "
        f"ContentDate/Start ge '{start_date}T00:00:00.000Z' and "
        f"ContentDate/Start le '{end_date}T23:59:59.999Z'"
    )
    return {
        "$select": "Id,Name,ContentDate,PublicationDate",
        "$filter": filter_value,
        "$count": "true",
        "$top": PAGE_SIZE,
        "$orderby": "ContentDate/Start asc",
    }


def _normalise_product(item: dict) -> dict:
    name = str(item.get("Name") or "")
    content_date = item.get("ContentDate") or {}
    dataset = None
    for code, metadata in PRODUCTS.items():
        if metadata["dataset_id"] in name.casefold():
            dataset = code
            break
    if dataset is None:
        # The catalogue product name carries the short product code.
        for code in PRODUCTS:
            if f"_{code}_" in name.upper():
                dataset = code
                break
    metadata = PRODUCTS.get(dataset, {}) if dataset else {}
    return {
        "id": item.get("Id"),
        "name": name,
        "product_type": dataset,
        "product_name": metadata.get("name"),
        "content_date_start": content_date.get("Start"),
        "content_date_end": content_date.get("End"),
        "publication_date": item.get("PublicationDate"),
        "resolution_m": metadata.get("resolution_m"),
        "sensor": metadata.get("sensor"),
        "data_semantics": metadata.get("semantics"),
        "support": "SATELLITE_PRODUCT_TILE",
    }


def parse_clms_catalogue_page(payload: dict) -> tuple[list[dict], str | None, int | None]:
    if not isinstance(payload, dict) or not isinstance(payload.get("value"), list):
        raise ValueError("clms_odata_response_missing_value_array")
    products = []
    for item in payload["value"]:
        if not isinstance(item, dict) or not item.get("Id") or not item.get("Name"):
            continue
        products.append(_normalise_product(item))
    next_link = payload.get("@odata.nextLink")
    if next_link is not None:
        parsed = urlparse(str(next_link))
        if parsed.scheme != "https" or parsed.hostname != CATALOGUE_HOST:
            raise ValueError("clms_odata_next_link_host_rejected")
    count = payload.get("@odata.count")
    return products, str(next_link) if next_link else None, count if isinstance(count, int) else None


async def discover_clms_csv_catalogue_files(
    *, product_types: str = "FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC",
    force_refresh: bool = False,
) -> dict:
    """Discover public CLMS CSV catalogue files; no account is required for these indexes."""
    selected = [value.strip().upper() for value in product_types.split(",") if value.strip()]
    if not selected or len(selected) != len(set(selected)):
        raise ValueError("product_types_must_be_nonempty_and_unique")
    unknown = sorted(set(selected) - set(PRODUCTS))
    if unknown:
        raise ValueError("unsupported_clms_product_types:" + ",".join(unknown))
    ids = [PRODUCTS[item]["dataset_id"] for item in selected]
    dataset_filter = " or ".join(f"attributes/dataset_id eq '{dataset_id}'" for dataset_id in ids)
    filter_value = f"Collection/Name eq 'CLMS' and ({dataset_filter})"
    cache_key = ",".join(selected)
    now = time.monotonic()
    cached = _csv_cache.get(cache_key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
        response = await client.get(CSV_CATALOGUE_URL, params={
            "$filter": filter_value,
            "$count": "true",
            "$top": 1000,
        })
        response.raise_for_status()
        payload = response.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("value"), list):
        raise ValueError("clms_csv_catalogue_response_missing_value_array")
    files = []
    for item in payload["value"]:
        if not isinstance(item, dict):
            continue
        attributes = item.get("attributes") or {}
        dataset_id = attributes.get("dataset_id")
        product_type = next((key for key in selected if PRODUCTS[key]["dataset_id"] == dataset_id), None)
        if product_type is None:
            continue
        csv_id = item.get("id")
        display_name = item.get("display_name") or item.get("name")
        digest = item.get("sha256_hash")
        size = item.get("file_size")
        if not csv_id or not display_name or not digest or not isinstance(size, int):
            continue
        files.append({
            "catalogue_file_id": csv_id,
            "display_name": display_name,
            "file_size_bytes": size,
            "sha256_file_digest": digest,
            "dataset_id": dataset_id,
            "product_type": product_type,
            "product_name": PRODUCTS[product_type]["name"],
            "file_format": attributes.get("fileformat"),
            "catalogue_file_url": f"{CSV_CATALOGUE_URL}({csv_id})/$value",
            "support": "PUBLIC_PRODUCT_CATALOGUE_INDEX",
        })
    result = {
        "status": "AVAILABLE" if files else "NO_CATALOGUE_FILES",
        "source_id": "COPERNICUS_CLMS_HR_WSI",
        "catalogue_api": CSV_CATALOGUE_URL,
        "catalogue_count_reported": payload.get("@odata.count"),
        "catalogue_files_found": len(files),
        "product_types_requested": selected,
        "catalogue_files": files,
        "csv_catalogue_download_requires_auth": False,
        "raster_download_status": "LISTA_SIN_CLAVE",
        "raster_download_requirement": "A Copernicus Data Space Ecosystem account and access token/S3 credentials are required for raster products.",
        "notice": "CSV catalogue files are public metadata indexes. Their s3path fields identify raster objects but do not grant anonymous raster download access.",
        "served_from_cache": False,
    }
    _csv_cache[cache_key] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
    return result


async def search_clms_hr_wsi_catalogue(
    *, west: float, south: float, east: float, north: float,
    start_date: str = "2016-09-01", end_date: str = "2025-12-31",
    product_types: str = "FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC",
    max_results: int = 500, force_refresh: bool = False,
) -> dict:
    if not isinstance(max_results, int) or max_results < 1 or max_results > MAX_RESULTS:
        raise ValueError(f"max_results_must_be_between_1_and_{MAX_RESULTS}")
    end_date = end_date or date.today().isoformat()
    start, end, selected = validate_clms_query(
        west, south, east, north, start_date, end_date, product_types
    )
    params = build_clms_odata_params(west, south, east, north, start, end, selected)
    cache_key = f"{west}:{south}:{east}:{north}:{start}:{end}:{','.join(selected)}:{max_results}"
    now = time.monotonic()
    cached = _cache.get(cache_key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result

    async with _lock:
        now = time.monotonic()
        cached = _cache.get(cache_key)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
            response = await client.get(CATALOGUE_URL, params=params)
            response.raise_for_status()
            payload = response.json()
            products, next_link, total_count = parse_clms_catalogue_page(payload)
            page_count = 1
            while next_link and len(products) < max_results and page_count < MAX_PAGES:
                response = await client.get(next_link)
                response.raise_for_status()
                page, next_link, page_count_value = parse_clms_catalogue_page(response.json())
                products.extend(page)
                page_count += 1
                if total_count is None:
                    total_count = page_count_value
            catalogue_truncated = bool(next_link) or len(products) > max_results
            products = products[:max_results]
        result = {
            "status": "AVAILABLE" if products else "NO_PRODUCTS_IN_QUERY",
            "source_id": "COPERNICUS_CLMS_HR_WSI",
            "catalogue_url": CATALOGUE_URL,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "product_types_requested": selected,
            "date_range": {"start": start, "end": end},
            "bbox_wgs84": {"west": west, "south": south, "east": east, "north": north},
            "catalogue_total_count": total_count,
            "products_returned": len(products),
            "pages_read": page_count,
            "catalogue_truncated": catalogue_truncated,
            "coverage_complete_for_query": not catalogue_truncated,
            "products": products,
            "download_status": "LISTA_SIN_CLAVE",
            "download_requirement": "A Copernicus Data Space Ecosystem account and access token are required for product downloads.",
            "licence_status": "COPERNICUS_OPEN_DATA_POLICY_TERMS_SNAPSHOT_REQUIRED",
            "commercial_use": "Not activated until current product terms and attribution snapshot are recorded.",
            "notice": (
                "Catalogue metadata only. Product rasters have not been downloaded or processed. "
                "FSC/GFSC are snow-cover products; SWS/WDS are snow-state classifications; "
                "SPS products are annual phenology. None is piste-level snow depth or SWE."
            ),
            "served_from_cache": False,
        }
        _cache[cache_key] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
        return result
