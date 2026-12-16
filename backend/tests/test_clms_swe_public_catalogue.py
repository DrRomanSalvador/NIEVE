import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "probe_clms_swe_public_cog_catalogue.py"
SPEC = importlib.util.spec_from_file_location("clms_swe_public_catalogue_probe", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_clms_swe_public_catalogue_matches_exact_daily_dates():
    assert MODULE._row_has_date({"datetime": "2025-03-25T00:00:00Z"}, "2025-03-25")
    assert MODULE._row_has_date({"filename": "swe_20260506_cog.tif"}, "2026-05-06")
    assert not MODULE._row_has_date({"filename": "swe_20260507_cog.tif"}, "2026-05-06")


def test_clms_swe_public_catalogue_extracts_only_geotiff_urls():
    row = {
        "date": "2025-03-25",
        "cog": "https://example.test/swe_20250325.tif",
        "netcdf": "https://example.test/swe_20250325.nc",
        "relative": "swe_20250325_cog.tiff",
    }
    urls = MODULE._candidate_urls(row)
    assert urls == [
        "https://example.test/swe_20250325.tif",
        "https://s3.waw3-1.cloudferro.com/swift/v1/CatalogueCSV/bio-geophysical/snow_water_equivalent/swe_northernhemisphere_5km_daily_v2/swe_20250325_cog.tiff",
    ]
