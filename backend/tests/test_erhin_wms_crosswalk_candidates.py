import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "probe_erhin_georeferenced_field.py"
SPEC = importlib.util.spec_from_file_location("erhin_georeferenced_field_probe", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_bachimana_wms_candidate_is_review_only_and_not_admitted_as_validation():
    observations = [
        {
            "observation_status": "MEASURED", "instrument": "Telenivómetro",
            "station_code": "6011", "station_name": "Bachimaña", "elevation_m": 2220,
            "snow_depth_cm": 300, "relative_density": 0.34,
            "campaign_id": "ERHIN_EBRO_2014_02_22", "measured_at": "2014-02-22",
        },
        {
            "observation_status": "MEASURED", "instrument": "Telenivómetro",
            "station_code": "6011", "station_name": "Bachimaña", "elevation_m": 2220,
            "snow_depth_cm": 330, "relative_density": None,
            "campaign_id": "ERHIN_EBRO_2014_03_14", "measured_at": "2014-03-14",
        },
        {
            "observation_status": "MEASURED", "instrument": "Telenivómetro",
            "station_code": "5004", "station_name": "Zas", "elevation_m": 2080,
            "snow_depth_cm": 360, "name_conflict": True,
            "campaign_id": "ERHIN_EBRO_2014_02_22", "measured_at": "2014-02-22",
        },
    ]
    stations = [
        {"id": "N002", "name": "Izas", "lat": 42.747, "lon": -0.432, "elevation_m": 2080},
        {"id": "N004", "name": "Bachimaña", "lat": 42.790, "lon": -0.220, "elevation_m": 2220},
    ]
    wms_info = {"results": [{
        "features": [{
            "id": "Telenivometros_Erhin.46",
            "geometry": {"type": "Point", "coordinates": [42.790937, -0.221041]},
            "properties": {
                "Nombre del telenivómetro": "BACHIMAÑA_TN",
                "Cód. del telenivómetro": "TN.04",
            },
        }],
    }]}
    candidates = MODULE.build_candidate_crosswalks(observations, stations, wms_info)
    assert len(candidates) == 2
    assert {item["campaign_id"] for item in candidates} == {
        "ERHIN_EBRO_2014_02_22", "ERHIN_EBRO_2014_03_14",
    }
    for item in candidates:
        assert item["status"] == "CANDIDATE_CROSSWALK_REQUIRES_OFFICIAL_CODE_CONFIRMATION"
        assert item["field_station_code"] == "6011"
        assert item["wms_station_code"] == "TN.04"
        assert item["field_vs_wms_code_crosswalk"] == "NOT_ESTABLISHED"
        assert item["eligible_for_independent_point_validation"] is False
        assert item["distance_from_published_station_point_m"] < 1000
