import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "probe_clms_sce_public_cog_catalogue.py"
SPEC = importlib.util.spec_from_file_location("clms_sce_public_catalogue_probe", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_clms_sce_public_catalogue_date_and_cog_url_discovery():
    assert MODULE._row_has_date({"date": "2025-03-25"}, "2025-03-25")
    assert MODULE._row_has_date({"file": "sce500_20261215_cog.tif"}, "2026-12-15")
    assert not MODULE._row_has_date({"file": "sce500_20261214_cog.tif"}, "2026-12-15")
    urls = MODULE._candidate_urls({"asset": "sce500_20250325.tif", "other": "sce500_20250325.nc"})
    assert len(urls) == 1
    assert urls[0].endswith("/sce500_20250325.tif")


def test_clms_sce500_scale_offset_and_product_flags_are_not_conflated():
    assert MODULE._decode_sce_dn(100) == {
        "raw_dn": 100, "fractional_snow_cover_percent": 0.0, "flag": None,
    }
    assert MODULE._decode_sce_dn(200) == {
        "raw_dn": 200, "fractional_snow_cover_percent": 100.0, "flag": None,
    }
    assert MODULE._decode_sce_dn(0)["flag"] == "OUTSIDE_AREA_OF_INTEREST"
    assert MODULE._decode_sce_dn(30)["flag"] == "CLOUD_MASK"
    assert MODULE._decode_sce_dn(255)["flag"] == "NO_DATA"
    assert MODULE._decode_sce_dn(99)["flag"] == "UNKNOWN_RAW_CODE"
