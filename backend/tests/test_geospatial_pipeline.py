import io
import json

import numpy as np
import pytest
import rasterio
from rasterio.warp import transform as transform_coordinates
from fastapi import FastAPI
from fastapi.testclient import TestClient
from rasterio.transform import from_origin

from app.catalog import PISTES
from app import geospatial_pipeline
from app.geospatial_pipeline import (
    _catalog_match, _normal_name, _parse_track, _track_metrics,
    fetch_osm_pistes, router,
)


def _metadata():
    return {
        "track_id": "formigal-test-track",
        "source": "GNSS",
        "horizontal_accuracy_m": 2.0,
        "vertical_accuracy_m": 3.0,
        "vertical_datum": "EGM2008",
        "crs": "EPSG:4326",
    }


def _gpx():
    return b"""<?xml version="1.0"?>
    <gpx version="1.1" creator="test">
      <trk><trkseg>
        <trkpt lat="42.75" lon="-0.35"><ele>1800</ele><time>2026-12-13T10:00:00Z</time></trkpt>
        <trkpt lat="42.75" lon="-0.34"><ele>1810</ele><time>2026-12-13T10:01:00Z</time></trkpt>
      </trkseg></trk>
    </gpx>"""


def test_track_parser_normalizes_times_and_metrics_from_real_coordinates():
    points = _parse_track("track.gpx", _gpx(), _metadata())
    metrics = _track_metrics(points)
    assert len(points) == 2
    assert points[0].time.utcoffset().total_seconds() == 0
    assert metrics["horizontal_length_m"] > 0
    assert metrics["cumulative_ascent_gnss_m"] == 10
    assert metrics["slope_source"] == "GNSS_elevation_and_horizontal_distance"


def test_track_parser_rejects_out_of_range_coordinates_and_naive_time():
    bad = b"""<gpx><trk><trkseg>
    <trkpt lat="142.75" lon="-0.35"><ele>1800</ele><time>2026-12-13T10:00:00</time></trkpt>
    <trkpt lat="42.74" lon="-0.34"><ele>1810</ele><time>2026-12-13T10:01:00Z</time></trkpt>
    </trkseg></trk></gpx>"""
    with pytest.raises(ValueError, match="Track validation failed"):
        _parse_track("bad.gpx", bad, _metadata())


def test_catalog_name_match_is_exact_not_fuzzy():
    assert _normal_name("Tres Hombres") == "tres hombres"
    assert _catalog_match("not-a-real-piste", "formigal") is None


def test_uploaded_dem_is_sampled_and_nodata_is_not_zero():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    buffer = io.BytesIO()
    xs, ys = transform_coordinates("EPSG:4326", "EPSG:25830", [-0.35, -0.34], [42.75, 42.75])
    origin_x, origin_y = xs[0] - 1500, ys[0] + 1500
    data = np.full((7, 7), 2000, dtype="float32")
    data[5, 4] = -9999
    with rasterio.open(
        buffer, "w", driver="GTiff", height=7, width=7, count=1,
        dtype="float32", crs="EPSG:25830",
        transform=from_origin(origin_x, origin_y, 500, 500),
        nodata=-9999,
    ) as dataset:
        dataset.write(data, 1)
        dataset.set_band_unit(1, "m")
    dem_bytes = buffer.getvalue()

    gpx_with_nodata = _gpx().replace(
        b"</trkseg>",
        b'<trkpt lat="42.74" lon="-0.34"><ele>1815</ele><time>2026-12-13T10:02:00Z</time></trkpt></trkseg>',
    )
    response = client.post(
        "/api/geospatial/track/analyse",
        data={
            "metadata_json": json.dumps(_metadata()),
            "dem_metadata_json": json.dumps({"product_id": "client-dem", "source": "fixture-only", "acquired_at": "2026-12-13T10:00:00Z", "vertical_datum": "EGM2008"}),
        },
        files={
            "track_file": ("track.gpx", gpx_with_nodata, "application/gpx+xml"),
            "dem_file": ("dem.tif", dem_bytes, "image/tiff"),
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["persisted"] is False
    assert result["dem"]["status"] == "sampled"
    assert result["dem"]["sample_count"] == 2
    assert result["dem"]["missing_sample_indices_1based"] == [3]
    assert result["dem"]["elevation_samples_m"][2] is None
    assert result["dem"]["mask"].startswith("NoData samples retained as null")
    assert result["dem"]["terrain_slope_degrees_per_track_point"][:2] == [0.0, 0.0]
    assert result["dem"]["terrain_aspect_degrees_clockwise_from_grid_north_per_track_point"][:2] == [None, None]


def test_dem_requires_declared_vertical_datum():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    buffer = io.BytesIO()
    with rasterio.open(
        buffer, "w", driver="GTiff", height=7, width=7, count=1,
        dtype="float32", crs="EPSG:25830",
        transform=from_origin(715000, 4735000, 500, 500), nodata=-9999,
    ) as dataset:
        dataset.write(np.ones((7, 7), dtype="float32"), 1)
        dataset.set_band_unit(1, "m")
    response = client.post(
        "/api/geospatial/track/analyse",
        data={"metadata_json": json.dumps(_metadata()), "dem_metadata_json": "{}"},
        files={
            "track_file": ("track.gpx", _gpx(), "application/gpx+xml"),
            "dem_file": ("dem.tif", buffer.getvalue(), "image/tiff"),
        },
    )
    assert response.status_code == 422
    assert "vertical_datum" in response.text


def test_geojson_and_csv_tracks_are_parsed_with_required_metadata():
    geojson = {
        "type": "Feature",
        "properties": {"times": ["2026-12-13T10:00:00Z", "2026-12-13T10:01:00Z"]},
        "geometry": {"type": "LineString", "coordinates": [[-0.35, 42.75, 1800], [-0.34, 42.75, 1810]]},
    }
    points = _parse_track("track.geojson", json.dumps(geojson).encode(), _metadata())
    assert len(points) == 2
    csv_data = (
        "lat,lon,ele,time\n"
        "42.75,-0.35,1800,2026-12-13T10:00:00Z\n"
        "42.75,-0.34,1810,2026-12-13T10:01:00Z\n"
    ).encode()
    csv_points = _parse_track("track.csv", csv_data, _metadata())
    assert len(csv_points) == 2
    assert csv_points[1].elevation_m == 1810


def test_live_osm_endpoint_marks_geometry_as_community_mapped(monkeypatch):
    piste = next(item for item in PISTES if item.resort == "formigal")

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "elements": [{
                    "type": "way",
                    "id": 123,
                    "geometry": [{"lon": -0.35, "lat": 42.75}, {"lon": -0.34, "lat": 42.76}],
                    "tags": {"piste:type": "downhill", "name": piste.name, "piste:difficulty": "red"},
                }]
            }

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(geospatial_pipeline.httpx, "AsyncClient", FakeAsyncClient)
    geospatial_pipeline._OSM_CACHE.clear()
    result = __import__("asyncio").run(fetch_osm_pistes("formigal"))
    assert result["source_status"] == "available"
    assert result["features"][0]["properties"]["catalog_piste_id"] == piste.id
    assert result["features"][0]["properties"]["geometry_status"] == "OSM_COMMUNITY_GEOMETRY_NOT_OPERATOR_VERIFIED"
    assert result["features"][0]["properties"]["geometry_verification_status"] == "SIN_GEOMETRIA_VERIFICADA"


def _sentinel_band_bytes(array, dtype, nodata):
    buffer = io.BytesIO()
    with rasterio.open(
        buffer, "w", driver="GTiff", height=array.shape[0], width=array.shape[1],
        count=1, dtype=dtype, crs="EPSG:25830",
        transform=from_origin(715000, 4735000, 10, 10), nodata=nodata,
    ) as dataset:
        dataset.write(array.astype(dtype), 1)
    return buffer.getvalue()


def test_sentinel2_l2a_uses_scl_masks_and_reports_only_product_snow_class():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    green = np.full((4, 4), 0.1, dtype="float32")
    swir = np.full((4, 4), 0.05, dtype="float32")
    scl = np.full((4, 4), 4, dtype="uint8")
    scl[0, 0] = 11
    scl[0, 1] = 8
    scl[0, 2] = 3
    scl[0, 3] = 0
    scl[1, 0] = 7
    response = client.post(
        "/api/geospatial/sentinel2/analyse",
        data={"metadata_json": json.dumps({
            "product_id": "S2A_fixture",
            "acquired_at": "2026-12-13T10:00:00Z",
            "processing_level": "L2A",
            "radiometric_unit": "reflectance",
            "bands": ["B03", "B11", "SCL"],
        })},
        files={
            "green_band": ("B03.tif", _sentinel_band_bytes(green, "float32", -9999), "image/tiff"),
            "swir_band": ("B11.tif", _sentinel_band_bytes(swir, "float32", -9999), "image/tiff"),
            "scl_band": ("SCL.tif", _sentinel_band_bytes(scl, "uint8", 0), "image/tiff"),
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["processing_status"] == "PIXELS_PROCESSED_IN_MEMORY"
    assert result["valid_pixel_count"] == 12
    assert result["scl_snow_ice_fraction_of_valid_pixels"] == pytest.approx(1 / 12)
    assert result["ndsi_valid_pixel_median"] == pytest.approx(1 / 3)
    assert result["persisted"] is False
    assert result["footprint_geojson"]["type"] == "Polygon"


def test_sentinel2_rejects_naive_acquisition_timestamp():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    band = _sentinel_band_bytes(np.ones((2, 2), dtype="uint16"), "uint16", 0)
    response = client.post(
        "/api/geospatial/sentinel2/analyse",
        data={"metadata_json": json.dumps({
            "product_id": "S2_fixture", "acquired_at": "2026-12-13T10:00:00",
            "processing_level": "L2A", "radiometric_unit": "reflectance",
            "bands": ["B03", "B11", "SCL"],
        })},
        files={
            "green_band": ("B03.tif", band, "image/tiff"),
            "swir_band": ("B11.tif", band, "image/tiff"),
            "scl_band": ("SCL.tif", band, "image/tiff"),
        },
    )
    assert response.status_code == 422
    assert "timezone-aware" in response.text


def test_sentinel1_rtc_reports_backscatter_without_snow_classification():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    vv = _sentinel_band_bytes(np.full((4, 4), -12, dtype="float32"), "float32", -9999)
    vh = _sentinel_band_bytes(np.full((4, 4), -19, dtype="float32"), "float32", -9999)
    response = client.post(
        "/api/geospatial/sentinel1/analyse",
        data={"metadata_json": json.dumps({
            "product_id": "S1A_RTC_fixture",
            "acquired_at": "2026-12-13T10:00:00Z",
            "processing_level": "RTC",
            "radiometric_quantity": "gamma0_db",
            "units": "dB",
            "terrain_correction_applied": True,
            "orbit_direction": "ascending",
            "incidence_angle_deg": 37.5,
            "polarizations": ["VV", "VH"],
        })},
        files={
            "vv_band": ("VV.tif", vv, "image/tiff"),
            "vh_band": ("VH.tif", vh, "image/tiff"),
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["vv"]["median_db"] == -12
    assert result["vh"]["median_db"] == -19
    assert result["snow_state_inference"] == "NOT_PERFORMED"
    assert result["persisted"] is False
