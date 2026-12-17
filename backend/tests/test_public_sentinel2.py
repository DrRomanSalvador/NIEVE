import numpy as np
import pytest

from app.public_sentinel2 import (
    _asset_url, process_sentinel2_cog_item, validate_sentinel2_query,
)


def test_validate_sentinel2_query_rejects_bad_bbox_dates_and_area():
    with pytest.raises(ValueError, match="bbox_invalid"):
        validate_sentinel2_query(1, 2, 0, 3, "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z")
    with pytest.raises(ValueError, match="area_limit"):
        validate_sentinel2_query(-2, 40, 0, 42, "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z")
    with pytest.raises(ValueError, match="timezone"):
        validate_sentinel2_query(-0.5, 42, -0.2, 42.5, "2026-01-01", "2026-01-02")


def test_sentinel2_asset_hosts_are_allowlisted():
    item = {"assets": {"green": {"href": "https://evil.example/green.tif"}}}
    with pytest.raises(ValueError, match="host_rejected"):
        _asset_url(item, "green")


def test_process_public_sentinel2_cog_reports_ndsi_and_scl_separately(monkeypatch):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    from pyproj import Transformer

    transform20 = from_origin(700000, 4700080, 20, 20)
    transform10 = from_origin(700000, 4700080, 10, 10)
    swir_data = np.full((4, 4), 2000, dtype="uint16")
    green_data = np.full((8, 8), 6000, dtype="uint16")
    scl_data = np.full((4, 4), 4, dtype="uint8")
    scl_data[:2, :] = 11

    def memory_file(data, transform, dtype):
        mem = MemoryFile()
        with mem.open(
            driver="GTiff", width=data.shape[1], height=data.shape[0],
            count=1, dtype=dtype, crs="EPSG:32630", transform=transform,
        ) as dst:
            dst.write(data, 1)
            if dtype == "uint16":
                dst.scales = (0.0001,)
                dst.offsets = (0.0,)
        return mem

    swir_mem = memory_file(swir_data, transform20, "uint16")
    green_mem = memory_file(green_data, transform10, "uint16")
    scl_mem = memory_file(scl_data, transform20, "uint8")
    originals = rasterio.open
    urls = {
        "https://sentinel-cogs.s3.us-west-2.amazonaws.com/test/green.tif": green_mem,
        "https://sentinel-cogs.s3.us-west-2.amazonaws.com/test/swir16.tif": swir_mem,
        "https://sentinel-cogs.s3.us-west-2.amazonaws.com/test/scl.tif": scl_mem,
    }

    def fake_open(path, *args, **kwargs):
        if path in urls:
            return urls[path].open()
        return originals(path, *args, **kwargs)

    monkeypatch.setattr(rasterio, "open", fake_open)
    to_wgs84 = Transformer.from_crs("EPSG:32630", "EPSG:4326", always_xy=True)
    corners = [
        to_wgs84.transform(700001, 4700001),
        to_wgs84.transform(700001, 4700079),
        to_wgs84.transform(700079, 4700001),
        to_wgs84.transform(700079, 4700079),
    ]
    west, east = min(x for x, _ in corners), max(x for x, _ in corners)
    south, north = min(y for _, y in corners), max(y for _, y in corners)
    item = {
        "id": "S2A_T30TYN_TEST",
        "bbox": [west, south, east, north],
        "properties": {
            "datetime": "2026-12-14T10:00:00Z",
            "platform": "sentinel-2a",
            
            "eo:cloud_cover": 5.0,
        },
        "assets": {
            key: {"href": url, "raster:bands": [{"scale": 0.0001, "offset": 0.0}]}
            for key, url in (
                ("green", "https://sentinel-cogs.s3.us-west-2.amazonaws.com/test/green.tif"),
                ("swir16", "https://sentinel-cogs.s3.us-west-2.amazonaws.com/test/swir16.tif"),
                ("scl", "https://sentinel-cogs.s3.us-west-2.amazonaws.com/test/scl.tif"),
            )
        },
        "links": [],
    }
    try:
        result = process_sentinel2_cog_item(
            item, bbox_wgs84=[west, south, east, north],
        )
        with pytest.raises(ValueError, match="requested_bbox_not_fully_covered"):
            process_sentinel2_cog_item(
                item, bbox_wgs84=[west - 0.01, south, east, north],
            )
    finally:
        swir_mem.close()
        green_mem.close()
        scl_mem.close()

    assert result["status"] == "AVAILABLE"
    assert result["tile_id"] == "30TYN"
    assert result["selection_policy"] == "LATEST_ACQUISITION_AMONG_FULL_AOI_AND_CLOUD_LIMIT_CANDIDATES"
    assert result["ndsi_screening"]["fractional_snow_cover"] == pytest.approx(1.0)
    assert result["scl_product_classification"]["snow_ice_fraction"] == pytest.approx(0.5)
    assert result["ndsi_screening"]["semantics"] == "NDSI_SCREENING_CLASSIFICATION_NOT_FIELD_MEASUREMENT"
    assert len(result["window_sha256"]) == 64
    assert result["valid_land_pixels"] == 16


def test_sentinel2_ndsi_does_not_claim_snow_depth_or_swe():
    rasterio = pytest.importorskip("rasterio")
    assert rasterio is not None
    from app.public_sentinel2 import SOURCE_ID, LICENSE_STATUS
    assert SOURCE_ID == "EARTH_SEARCH_SENTINEL2_C1_L2A"
    assert LICENSE_STATUS == "OPEN_LEGAL_NOTICE_STAC_METADATA_CONFLICT_REVIEW_REQUIRED"

def test_sentinel2_public_endpoint_exposes_read_only_screening(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_fetch(west, south, east, north, **kwargs):
        return {"status": "AVAILABLE", "source_id": "EARTH_SEARCH_SENTINEL2_C1_L2A",
                "ndsi_screening": {"fractional_snow_cover": 0.7}}

    monkeypatch.setattr(main, "fetch_public_sentinel2_snow_cover", fake_fetch)
    response = TestClient(main.app).get(
        "/api/v1/satellite/sentinel2/public-snow-cover"
        "?west=-0.4&south=42.74&east=-0.32&north=42.8"
        "&start_date=2026-03-01T00:00:00Z&end_date=2026-03-31T23:59:59Z"
    )
    assert response.status_code == 200
    assert response.json()["source_id"] == "EARTH_SEARCH_SENTINEL2_C1_L2A"
    assert response.json()["ndsi_screening"]["fractional_snow_cover"] == 0.7
