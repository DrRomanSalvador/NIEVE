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



def test_swe_catalogue_parser_preserves_semicolon_separated_s3_metadata():
    source = (
        "id;name;content_length;s3_path;bbox\n"
        "abc;daily_swe_20250325;1234;s3://eodata/CLMS/swe_20250325;POLYGON((0 0))\n"
    )
    delimiter, columns, rows = MODULE._parse_catalogue(source)
    assert delimiter == ";"
    assert columns == ["id", "name", "content_length", "s3_path", "bbox"]
    assert rows[0]["id"] == "abc"
    assert rows[0]["s3_path"] == "s3://eodata/CLMS/swe_20250325"
    assert rows[0]["bbox"] == "POLYGON((0 0))"


def test_clms_swe_access_note_distinguishes_public_catalogue_from_pixel_access():
    note = MODULE.ACCESS_NOTE.casefold()
    assert "public csv catalogue" in note
    assert "byoc process api" in note
    assert "oauth" in note
    assert "excludes mountainous regions" in note


def test_clms_swe_product_is_excluded_from_mountain_resort_domain():
    assert MODULE.DOMAIN_ELIGIBILITY["eligible_for_formigal_panticosa"] is False
    assert "excludes mountainous regions" in MODULE.DOMAIN_ELIGIBILITY["reason"]
    assert "assimilates synoptic in-situ" in MODULE.DOMAIN_ELIGIBILITY["algorithm_dependency"]
