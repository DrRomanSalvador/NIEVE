import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "probe_aemet_conventional_snow_depth.py"
SPEC = importlib.util.spec_from_file_location("aemet_snow_probe", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_aemet_probe_preserves_raw_snow_related_observation_fields():
    result = MODULE.extract_snow_related_fields([
        {"idema": "9445L", "fint": "2026-12-16T10:00:00", "nie": 35, "espesor_nieve": 42, "prec": 0.0},
        {"idema": "9451F", "fint": "2026-12-16T10:00:00", "nie": None, "ta": 1.2},
    ])
    assert result["record_count"] == 2
    assert result["snow_related_field_names"] == ["espesor_nieve", "nie"]
    assert result["snow_related_record_count"] == 2
    assert result["snow_related_records"][0]["raw_snow_related_fields"]["nie"] == 35
    assert result["snow_related_records"][0]["raw_snow_related_fields"]["espesor_nieve"] == 42
