import numpy as np
import pytest

from app.public_dem import validate_utm30_bbox, summarize_cnig_mdt05_bytes


def test_cnig_bbox_validation_limits_area_and_rejects_non_finite():
    assert validate_utm30_bbox(700000, 4700000, 701000, 4701000) == (700000, 4700000, 701000, 4701000)
    with pytest.raises(ValueError, match="finite"):
        validate_utm30_bbox(float("nan"), 4700000, 701000, 4701000)
    with pytest.raises(ValueError, match="5000 m"):
        validate_utm30_bbox(700000, 4700000, 706000, 4701000)


def test_cnig_mdt05_summary_validates_epsg_resolution_and_nodata():
    rasterio = pytest.importorskip("rasterio")
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin

    array = np.array([[100.0, 110.0], [120.0, -9999.0]], dtype="float32")
    profile = {
        "driver": "GTiff", "height": 2, "width": 2, "count": 1,
        "dtype": "float32", "crs": "EPSG:25830", "transform": from_origin(700000, 4700010, 5, 5),
        "nodata": -9999.0,
    }
    with MemoryFile() as mem:
        with mem.open(**profile) as dst:
            dst.write(array, 1)
        content = mem.read()
    result = summarize_cnig_mdt05_bytes(content, (700000, 4700000, 700010, 4700010))
    assert result["status"] == "AVAILABLE"
    assert result["valid_pixel_count"] == 3
    assert result["nodata_pixel_count"] == 1
    assert result["elevation_m"]["min"] == 100.0
    assert result["elevation_m"]["max"] == 120.0
    assert result["measurement_semantics"] == "bare_earth_terrain_elevation_not_snow_surface"


def test_cnig_mdt05_summary_rejects_missing_nodata():
    pytest.importorskip("rasterio")
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin

    profile = {
        "driver": "GTiff", "height": 2, "width": 2, "count": 1,
        "dtype": "float32", "crs": "EPSG:25830", "transform": from_origin(700000, 4700010, 5, 5),
    }
    with MemoryFile() as mem:
        with mem.open(**profile) as dst:
            dst.write(np.ones((2, 2), dtype="float32"), 1)
        content = mem.read()
    with pytest.raises(ValueError, match="NoData"):
        summarize_cnig_mdt05_bytes(content, (700000, 4700000, 700010, 4700010))


def test_cnig_mdt05_api_returns_official_terrain_metadata(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_dem(xmin, ymin, xmax, ymax):
        return {"status": "AVAILABLE", "source_id": "CNIG_MDT05",
                "crs": "EPSG:25830", "pixel_size_m": [5.0, 5.0],
                "measurement_semantics": "bare_earth_terrain_elevation_not_snow_surface"}

    monkeypatch.setattr(main, "fetch_cnig_mdt05", fake_dem)
    response = TestClient(main.app).get(
        "/api/v1/geospatial/cnig-mdt05?xmin=700000&ymin=4700000&xmax=701000&ymax=4701000"
    )
    assert response.status_code == 200
    assert response.json()["source_id"] == "CNIG_MDT05"
    assert response.json()["crs"] == "EPSG:25830"


def test_cnig_mdt05_api_rejects_invalid_bbox():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get(
        "/api/v1/geospatial/cnig-mdt05?xmin=700000&ymin=4700000&xmax=699000&ymax=4701000"
    )
    assert response.status_code == 422
