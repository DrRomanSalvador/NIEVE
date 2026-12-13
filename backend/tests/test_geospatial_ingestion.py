import pytest
from pydantic import ValidationError

from app.geospatial import GPSPoint, RasterAssetMetadata


def test_gps_point_requires_timezone_aware_utc_and_accuracy_metadata():
    point = GPSPoint(
        latitude=42.77, longitude=-0.36, elevation_m=1800,
        time="2026-12-13T10:00:00Z", track_id="track-1", source="GNSS",
        horizontal_accuracy_m=3.0, vertical_accuracy_m=5.0,
        vertical_datum="EGM2008",
    )
    assert point.crs == "EPSG:4326"
    assert point.time.utcoffset().total_seconds() == 0


def test_gps_point_rejects_naive_time():
    with pytest.raises(ValidationError, match="timezone-aware"):
        GPSPoint(
            latitude=42.77, longitude=-0.36, elevation_m=1800,
            time="2026-12-13T10:00:00", track_id="track-1", source="GNSS",
            horizontal_accuracy_m=3.0, vertical_accuracy_m=5.0,
            vertical_datum="EGM2008",
        )


def test_dem_requires_vertical_datum():
    with pytest.raises(ValidationError, match="vertical datum"):
        RasterAssetMetadata(
            asset_type="dem", product_id="dem-1", processing_level="COG",
            acquired_at="2026-12-13T10:00:00Z", crs="EPSG:25830",
            width=100, height=100, resolution_x_m=10, resolution_y_m=10,
            geotransform=(0, 10, 0, 0, 0, -10), nodata=-9999, nodata_mask_applied=True, units="m",
            valid_pixel_fraction=0.98,
        )


def test_sentinel2_requires_cloud_and_shadow_mask_metadata():
    with pytest.raises(ValidationError, match="cloud/shadow"):
        RasterAssetMetadata(
            asset_type="sentinel2", product_id="S2-1", processing_level="L2A",
            acquired_at="2026-12-13T10:00:00Z", crs="EPSG:32630",
            width=100, height=100, resolution_x_m=10, resolution_y_m=10,
            geotransform=(0, 10, 0, 0, 0, -10), nodata=0, nodata_mask_applied=True, units="reflectance",
            valid_pixel_fraction=0.8, cloud_shadow_mask_applied=False,
            cloud_fraction=0.2,
        )


def test_sentinel1_requires_polarization_orbit_and_incidence_angle():
    with pytest.raises(ValidationError, match="polarization"):
        RasterAssetMetadata(
            asset_type="sentinel1", product_id="S1-1", processing_level="GRD",
            acquired_at="2026-12-13T10:00:00Z", crs="EPSG:32630",
            width=100, height=100, resolution_x_m=10, resolution_y_m=10,
            geotransform=(0, 10, 0, 0, 0, -10), nodata=0, nodata_mask_applied=True, units="sigma0",
            valid_pixel_fraction=0.9,
        )


def test_valid_dem_metadata_is_not_claimed_as_pixel_or_snow_validation():
    asset = RasterAssetMetadata(
        asset_type="dem", product_id="dem-1", processing_level="COG",
        acquired_at="2026-12-13T10:00:00Z", crs="EPSG:25830",
        width=100, height=100, resolution_x_m=10, resolution_y_m=10,
        geotransform=(0, 10, 0, 0, 0, -10), nodata=-9999, nodata_mask_applied=True, units="m",
        valid_pixel_fraction=0.98, vertical_datum="EGM2008",
    )
    assert asset.admission_status() == "metadata_validated_pixels_not_inspected_or_calibrated"


def test_geometry_provenance_contract_and_client_visibility():
    from app.geospatial import PisteGeometryMetadata, client_visible_geometry_records
    common = {
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
        "fetched_at": "2026-12-13T12:00:00Z",
        "sha256": "a" * 64,
        "method": "Overpass OSM vector geometry",
    }
    osm = PisteGeometryMetadata(
        geometry_source="OSM", geometry_status="OSM_COMMUNITY", **common
    )
    draft = PisteGeometryMetadata(
        geometry_source="BORRADOR_ALGORITMICO",
        geometry_status="DIGITIZED_UNREVIEWED",
        license="internal", attribution="internal",
        fetched_at="2026-12-13T12:00:00Z", sha256="b" * 64,
        method="algorithmic draft",
    )
    reviewed = PisteGeometryMetadata(
        geometry_source="DIGITALIZADA_ORTOFOTO",
        geometry_status="DIGITIZED_REVIEWED",
        license="written permission", attribution="owner attribution",
        fetched_at="2026-12-13T12:00:00Z", sha256="c" * 64,
        method="permitted digitization", reviewer="reviewer-1",
        reviewed_at="2026-12-13T13:00:00Z",
    )
    assert osm.client_visible is True
    assert draft.client_visible is False
    assert reviewed.client_visible is True
    assert len(client_visible_geometry_records([osm, draft, reviewed])) == 2


def test_osm_geometry_requires_odbl_attribution():
    from pydantic import ValidationError
    from app.geospatial import PisteGeometryMetadata
    with pytest.raises(ValidationError, match="ODbL-1.0"):
        PisteGeometryMetadata(
            geometry_source="OSM", geometry_status="OSM_COMMUNITY",
            license="unknown", attribution="unknown",
            fetched_at="2026-12-13T12:00:00Z", sha256="a" * 64,
            method="Overpass",
        )
