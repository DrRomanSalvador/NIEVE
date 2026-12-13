"""Read-only Phase 5 pilot upload validation tests; fixtures are not field data."""
import json

from app.phase5_validation import ValidationRequest, validate_upload


def test_snow_csv_is_validated_without_persistence():
    content = (
        "observation_id,piste_id,sample_site_id,observed_at,latitude,longitude,"
        "snow_depth_cm,measurement_method,quality_flag,operator_or_source\n"
        "fixture-1,for-001,site-1,2026-12-13T10:00:00Z,42.7,-0.3,25,manual,unchecked,fixture\n"
    )
    result = validate_upload(ValidationRequest(kind="snow_csv", filename="fixture.csv", content=content))
    assert result["status"] == "valid"
    assert result["accepted"] == 1
    assert result["persisted"] is False


def test_snow_json_rejects_timezone_naive_records():
    record = {
        "observation_id": "fixture-1", "piste_id": "for-001", "sample_site_id": "site-1",
        "observed_at": "2026-12-13T10:00:00", "latitude": 42.7, "longitude": -0.3,
        "snow_depth_cm": 25, "measurement_method": "manual", "quality_flag": "unchecked",
        "operator_or_source": "fixture",
    }
    result = validate_upload(ValidationRequest(kind="snow_json", filename="fixture.json", content=json.dumps(record)))
    assert result["status"] == "rejected"
    assert result["rejected"] == 1
    assert result["persisted"] is False


def test_raster_metadata_requires_declared_dem_vertical_datum():
    record = {
        "asset_type": "dem", "product_id": "fixture-dem", "processing_level": "COG",
        "acquired_at": "2026-12-13T10:00:00Z", "crs": "EPSG:25830",
        "width": 100, "height": 100, "resolution_x_m": 10, "resolution_y_m": 10,
        "geotransform": [0, 10, 0, 0, 0, -10], "nodata": -9999,
        "nodata_mask_applied": True, "units": "m", "valid_pixel_fraction": 0.98,
    }
    result = validate_upload(ValidationRequest(kind="raster_metadata", filename="dem.json", content=json.dumps(record)))
    assert result["status"] == "rejected"
    assert "vertical datum" in result["errors"][0]["errors"][0]["message"]


def test_gpx_requires_explicit_accuracy_and_vertical_datum_metadata():
    content = '<gpx><trk><trkseg><trkpt lat="42.7" lon="-0.3"><ele>1800</ele><time>2026-12-13T10:00:00Z</time></trkpt></trkseg></trk></gpx>'
    result = validate_upload(ValidationRequest(kind="gpx", filename="track.gpx", content=content))
    assert result["status"] == "rejected"
    assert result["persisted"] is False


def test_geojson_track_uses_declared_gps_metadata_and_times():
    payload = {
        "type": "Feature",
        "properties": {"track_id": "track-1", "source": "GNSS", "horizontal_accuracy_m": 2.5,
                       "vertical_accuracy_m": 4.0, "vertical_datum": "EGM2008",
                       "times": ["2026-12-13T10:00:00Z", "2026-12-13T10:01:00Z"],
                       "display_name": "not-a-contract-field"},
        "geometry": {"type": "LineString", "coordinates": [[-0.3, 42.7, 1800], [-0.31, 42.71, 1810]]},
    }
    result = validate_upload(ValidationRequest(kind="geojson", filename="track.geojson", content=json.dumps(payload)))
    assert result["status"] == "valid"
    assert result["accepted"] == 2
    assert result["persisted"] is False


def test_geojson_rejects_non_feature_root_without_server_error():
    result = validate_upload(ValidationRequest(kind="geojson", filename="bad.geojson", content="[]"))
    assert result["status"] == "rejected"
    assert result["persisted"] is False


def test_gpx_accepts_track_only_with_explicit_quality_metadata():
    content = '<gpx><trk><trkseg><trkpt lat="42.7" lon="-0.3"><ele>1800</ele><time>2026-12-13T10:00:00Z</time></trkpt></trkseg></trk></gpx>'
    metadata = {"track_id": "track-1", "source": "GNSS", "horizontal_accuracy_m": 2.5,
                "vertical_accuracy_m": 4.0, "vertical_datum": "EGM2008"}
    result = validate_upload(ValidationRequest(kind="gpx", filename="track.gpx", content=content, metadata=metadata))
    assert result["status"] == "valid"
    assert result["accepted"] == 1


from app.phase5_validation import geospatial_sources, validate_geospatial_track


def test_gps_track_metrics_are_derived_from_submitted_coordinates_only():
    metadata = {"track_id": "fixture-track", "source": "GNSS fixture",
                "horizontal_accuracy_m": 2.0, "vertical_accuracy_m": 3.0,
                "vertical_datum": "EGM2008"}
    payload = {
        "type": "Feature",
        "properties": {**metadata, "times": ["2026-12-13T10:00:00Z", "2026-12-13T10:01:00Z"]},
        "geometry": {"type": "LineString", "coordinates": [[-0.3, 42.7, 1800], [-0.31, 42.71, 1810]]},
    }
    request = ValidationRequest(kind="geojson", filename="fixture.geojson", content=json.dumps(payload))
    result = validate_geospatial_track(request)
    assert result["status"] == "valid"
    assert result["persisted"] is False
    assert result["geometry_status"] == "submitted_track_schema_validated_not_source_authenticated"
    assert result["metrics"]["horizontal_length_m"] > 0
    assert result["metrics"]["ascent_m"] == 10
    assert result["metrics"]["grade_source"] == "submitted_GNSS_elevation_only"


def test_gps_track_rejects_non_monotonic_timestamps():
    metadata = {"track_id": "fixture-track", "source": "GNSS fixture",
                "horizontal_accuracy_m": 2.0, "vertical_accuracy_m": 3.0,
                "vertical_datum": "EGM2008"}
    payload = {
        "type": "Feature",
        "properties": {**metadata, "times": ["2026-12-13T10:01:00Z", "2026-12-13T10:00:00Z"]},
        "geometry": {"type": "LineString", "coordinates": [[-0.3, 42.7, 1800], [-0.31, 42.71, 1810]]},
    }
    result = validate_geospatial_track(ValidationRequest(kind="geojson", filename="fixture.geojson", content=json.dumps(payload)))
    assert result["status"] == "rejected"
    assert result["persisted"] is False


def test_gps_track_rejects_out_of_range_coordinates():
    metadata = {"track_id": "fixture-track", "source": "GNSS fixture",
                "horizontal_accuracy_m": 2.0, "vertical_accuracy_m": 3.0,
                "vertical_datum": "EGM2008"}
    payload = {
        "type": "Feature",
        "properties": {**metadata, "times": ["2026-12-13T10:00:00Z", "2026-12-13T10:01:00Z"]},
        "geometry": {"type": "LineString", "coordinates": [[-0.3, 42.7, 1800], [200, 42.71, 1810]]},
    }
    result = validate_geospatial_track(ValidationRequest(kind="geojson", filename="fixture.geojson", content=json.dumps(payload)))
    assert result["status"] == "rejected"


def test_geospatial_sources_report_catalogues_without_claiming_loaded_pixels():
    result = geospatial_sources()
    assert result["dem"]["status"] == "catalogue_available_pixels_not_loaded"
    assert result["sentinel"]["status"] == "catalogue_available_products_not_loaded"
    assert result["raster_processing"]["status"] == "metadata_validation_only_pixels_not_processed"


def test_gps_csv_track_requires_explicit_accuracy_and_returns_metrics():
    content = (
        "latitude,longitude,elevation_m,time,track_id,source,horizontal_accuracy_m,vertical_accuracy_m,vertical_datum\n"
        "42.7,-0.3,1800,2026-12-13T10:00:00Z,fixture,GNSS,2,3,EGM2008\n"
        "42.71,-0.31,1810,2026-12-13T10:01:00Z,fixture,GNSS,2,3,EGM2008\n"
    )
    result = validate_geospatial_track(ValidationRequest(kind="gps_csv", filename="track.csv", content=content))
    assert result["status"] == "valid"
    assert result["metrics"]["point_count"] == 2
    assert result["persisted"] is False
