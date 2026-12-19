import asyncio
from datetime import date

import pytest

from app import clms_raster_ingestion as module


def test_catalogue_parser_supports_semicolon_delimited_clms_index():
    rows = module.parse_catalogue(
        "id;name;s3_path;date\n"
        "1;sce_20261215;https://s3.waw3-1.cloudferro.com/swift/v1/a.tif;2026-12-15\n"
    )
    assert rows[0]["id"] == "1"
    assert rows[0]["name"] == "sce_20261215"


def test_catalogue_date_extracts_iso_and_compact_date_tokens():
    assert module.row_date({"filename": "sce_20261215_cog.tif"}) == date(2026, 12, 15)
    assert module.row_date({"datetime": "2026-12-15T00:00:00Z"}) == date(2026, 12, 15)
    assert module.row_date({"nominal_date": "2017-12-11T00:00:00.000"}) == date(2017, 12, 11)
    assert module.row_date({"s3_path": "s3://eodata/CLMS/2017/12/11/product_cog"}) == date(2017, 12, 11)
    assert module.row_date({"date": "2026-12-15", "publication_date": "2026-12-16"}) == date(2026, 12, 15)
    assert module.row_date({"filename": "sce_20261345_cog.tif"}) is None


def test_candidate_cog_urls_preserves_trusted_eodata_s3_paths_and_rejects_untrusted_hosts():
    s3_path = "s3://eodata/CLMS/bio-geophysical/snow_cover_extent/product/2026/12/15/product_cog"
    urls = module.candidate_cog_urls({
        "s3_path": s3_path,
        "a": "https://eodata.cloudferro.com/eodata/CLMS/other.tif",
        "cdse": "https://eodata.dataspace.copernicus.eu/eodata/CLMS/SCE/product_cog.tif",
        "b": "https://evil.example/eodata/a.tif",
        "c": "http://eodata.cloudferro.com/eodata/a.tif",
        "d": "s3://other-bucket/a.tif",
        "e": "s3://eodata/CLMS/../private/object",
        "f": "https://s3.waw3-1.cloudferro.com/swift/v1/eodata/legacy.tif",
    })
    assert urls == [
        s3_path,
        "s3://eodata/CLMS/SCE/product_cog.tif",
    ]
    assert module.EODATA_S3_ENDPOINT == "eodata.dataspace.copernicus.eu"


def test_s3_raster_access_fails_closed_without_eodata_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("CLMS_S3_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("CLMS_S3_SECRET_ACCESS_KEY", raising=False)
    station = {"id": "N002", "longitude": -0.43, "latitude": 42.75, "elevation_m": 2080.0}
    with pytest.raises(RuntimeError, match="clms_s3_credentials_not_configured"):
        module._extract_station_window(
            "s3://eodata/CLMS/bio-geophysical/snow_cover_extent/product/2026/12/15/product_cog",
            "N002", date(2026, 12, 15), tmp_path, station,
        )


def test_sce_dn_counts_keep_fractional_snow_and_quality_flags_separate():
    import numpy as np

    valid, flags, total = module._decode_counts(np.array([100, 150, 200, 30, 255, 7]))
    assert valid == 3
    assert flags == {"CLOUD_MASK": 1, "NO_DATA": 1, "UNKNOWN_RAW_CODE": 1}
    assert total == 6


def test_storage_fails_closed_without_a_persistent_volume(monkeypatch, tmp_path):
    monkeypatch.setenv("CLMS_RASTER_STORAGE_PERSISTENT", "false")
    monkeypatch.setenv("CLMS_RASTER_ROOT", str(tmp_path))
    with pytest.raises(RuntimeError, match="persistent_volume_mount_not_verified"):
        module._storage_root()


def test_manual_clms_raster_endpoint_requires_ingestion_admin_token(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", "test-token")
    client = TestClient(app)
    response = client.post("/api/ingestion/clms-raster/run")
    assert response.status_code == 403


def test_manual_clms_raster_endpoint_runs_with_authorized_token(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", "test-token")

    async def fake_ingestion():
        return {"status": "ONLINE", "assets_written_or_verified": 2}

    monkeypatch.setattr(module, "ingest_clms_sce_rasters", fake_ingestion)
    client = TestClient(main.app)
    response = client.post(
        "/api/ingestion/clms-raster/run",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 200
    assert response.json()["assets_written_or_verified"] == 2

def test_storage_fails_closed_when_persistent_flag_is_set_without_a_mounted_volume(monkeypatch, tmp_path):
    from pathlib import Path

    monkeypatch.setenv("CLMS_RASTER_STORAGE_PERSISTENT", "true")
    monkeypatch.setenv("CLMS_RASTER_VOLUME_MOUNT", str(tmp_path))
    monkeypatch.setenv("CLMS_RASTER_ROOT", str(tmp_path / "clms"))
    monkeypatch.setattr(Path, "is_mount", lambda self: False)
    with pytest.raises(RuntimeError, match="persistent_volume_mount_not_verified"):
        module._storage_root()


def test_window_coverage_rejects_partial_aoi_when_station_centre_is_inside():
    from types import SimpleNamespace

    # Station centre can be inside the raster while the requested 20 km AOI
    # crosses its left edge. The window must not be clipped and called complete.
    centre_col = 2
    assert 0 <= centre_col < 100
    requested = SimpleNamespace(col_off=-8.0, row_off=20.0, width=20.0, height=20.0)
    with pytest.raises(ValueError, match="clms_sce_aoi_partial_coverage"):
        module._complete_window_bounds(requested, raster_width=100, raster_height=100)


def test_window_coverage_accepts_only_complete_integer_pixel_bounds():
    from types import SimpleNamespace

    requested = SimpleNamespace(col_off=10.2, row_off=20.1, width=30.2, height=40.2)
    assert module._complete_window_bounds(requested, 100, 100) == (10, 20, 41, 61)

def test_station_registry_uses_published_erhin_dataset_coordinates(monkeypatch):
    monkeypatch.delenv("ERHIN_PUBLISHED_DATASET_PATH", raising=False)
    stations = module._load_station_registry()
    assert stations["N002"] == {
        "id": "N002",
        "name": "Izas",
        "longitude": -0.43,
        "latitude": 42.75,
        "elevation_m": 2080.0,
    }
    assert stations["N004"] == {
        "id": "N004",
        "name": "Bachimaña",
        "longitude": -0.22,
        "latitude": 42.79,
        "elevation_m": 2220.0,
    }


def test_catalogue_date_parser_accepts_slash_delimited_dates():
    assert module.row_date({"filename": "sce_2026/12/15_cog.tif"}) == date(2026, 12, 15)


def test_ingestion_status_distinguishes_fresh_stale_and_unavailable_products():
    recent = [date(2026, 12, 15)]
    stale = [date(2026, 10, 2)]
    error = [{"error_types": ["HTTPError"]}]
    asset = [{"sha256": "abc"}]
    assert module._classify_ingestion_status([], [], []) == "NO_RECENT_PRODUCTS"
    assert module._classify_ingestion_status([], error, recent) == "UNAVAILABLE"
    assert module._classify_ingestion_status(asset, error, recent) == "DEGRADED"
    assert module._classify_ingestion_status(asset, [], recent) == "ONLINE"
    assert module._classify_ingestion_status([], error, stale, stale=True) == "UNAVAILABLE"
    assert module._classify_ingestion_status(asset, error, stale, stale=True) == "STALE_DEGRADED"
    assert module._classify_ingestion_status(asset, [], stale, stale=True) == "STALE_DATA"


def test_continuous_store_keeps_successful_stale_raster_as_last_success(monkeypatch):
    from app import continuous_store

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params=None):
            if query.lstrip().startswith("INSERT"):
                self.insert_params = params
            return self

        def fetchone(self):
            return None, None, None

    connection = FakeConnection()
    monkeypatch.setattr(continuous_store, "_connect", lambda: connection)
    monkeypatch.setattr(continuous_store, "_ensure_schema", lambda conn: None)
    result = continuous_store.put(
        "clms_sce_raster_ingestion",
        {"assets": [{"station_id": "N004", "sha256": "abc"}]},
        status="STALE_DATA",
    )
    assert result["last_success_at"] is not None
    assert connection.insert_params[6] is not None
    assert connection.insert_params[7] is not None


def test_continuous_store_does_not_mark_empty_stale_attempt_as_last_success(monkeypatch):
    from app import continuous_store

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params=None):
            if query.lstrip().startswith("INSERT"):
                self.insert_params = params
            return self

        def fetchone(self):
            return None, None, None

    connection = FakeConnection()
    monkeypatch.setattr(continuous_store, "_connect", lambda: connection)
    monkeypatch.setattr(continuous_store, "_ensure_schema", lambda conn: None)
    result = continuous_store.put(
        "clms_sce_raster_ingestion",
        {"assets": [], "errors": [{"station_id": "N004"}]},
        status="STALE_DEGRADED",
    )
    assert result["last_success_at"] is None
    assert connection.insert_params[6] is None
    assert connection.insert_params[7] is None


def test_stale_backfill_date_resolves_urls_from_selected_stale_rows():
    stale_day = date(2026, 10, 2)
    stale_rows = [
        (stale_day, ["s3://eodata/first.tif", "s3://eodata/second.tif"]),
        (stale_day, ["s3://eodata/first.tif"]),
        (date(2026, 10, 1), ["s3://eodata/older.tif"]),
    ]
    assert module._candidate_urls_for_date(stale_rows, stale_day) == [
        "s3://eodata/first.tif",
        "s3://eodata/second.tif",
    ]


def test_raster_reader_retains_safe_import_error_detail(monkeypatch, tmp_path):
    import asyncio

    def missing_dependency(*args, **kwargs):
        raise ImportError("No module named rasterio")

    monkeypatch.setattr(module, "_extract_station_window", missing_dependency)
    saved, error_types, error_details = asyncio.run(
        module._ingest_station_window_candidates(
            ["s3://eodata/example.tif"],
            "N002",
            date(2026, 10, 2),
            tmp_path,
            {},
            asyncio.Semaphore(1),
        )
    )
    assert saved is None
    assert error_types == ["ImportError"]
    assert error_details == ["No module named rasterio"]


def test_rasterio_env_error_detail_is_recorded_and_secrets_are_redacted(monkeypatch, tmp_path):
    class EnvError(Exception):
        pass

    monkeypatch.setenv("CLMS_S3_SECRET_ACCESS_KEY", "do-not-leak-this")
    station = {"id": "N002", "longitude": -0.43, "latitude": 42.75, "elevation_m": 2080.0}

    def fail(*args, **kwargs):
        raise EnvError("GDAL environment rejected secret=do-not-leak-this")

    monkeypatch.setattr(module, "_extract_station_window", fail)
    saved, error_types, error_details = asyncio.run(module._ingest_station_window_candidates(
        ["s3://eodata/CLMS/test/product_cog"], "N002", date(2026, 12, 15),
        tmp_path, station, asyncio.Semaphore(1),
    ))

    assert saved is None
    assert error_types == ["EnvError"]
    assert error_details == ["GDAL environment rejected secret=[REDACTED]"]
    assert "do-not-leak-this" not in str(error_details)


def test_raster_reader_retains_sanitized_rasterio_io_error_detail(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("CLMS_S3_ACCESS_KEY_ID", "access-secret")
    monkeypatch.setenv("CLMS_S3_SECRET_ACCESS_KEY", "secret-value")

    def fail(*args, **kwargs):
        raise RuntimeError(
            "Access denied for https://eodata.dataspace.copernicus.eu/object?X-Amz-Signature=signed-secret "
            "AWS_SECRET_ACCESS_KEY=secret-value"
        )

    monkeypatch.setattr(module, "_extract_station_window", fail)
    saved, error_types, error_details = asyncio.run(
        module._ingest_station_window_candidates(
            ["s3://eodata/example.tif"], "N002", date(2026, 10, 2),
            tmp_path, {}, asyncio.Semaphore(1),
        )
    )
    assert saved is None
    assert error_types == ["RuntimeError"]
    assert len(error_details) == 1
    assert "Access denied" in error_details[0]
    assert "?[REDACTED]" in error_details[0]
    assert "signed-secret" not in error_details[0]
    assert "secret-value" not in error_details[0]
