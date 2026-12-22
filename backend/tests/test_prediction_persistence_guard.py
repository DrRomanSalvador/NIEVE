from types import SimpleNamespace

from app.db import _has_observed_piste_initial_state


def _piste():
    return SimpleNamespace(id="for-001")


def _result():
    return {
        "initial_swe_status": "derived_from_piste_specific_depth_range",
        "initial_snow_observation": {
            "spatial_scope": "individual_piste",
            "piste_id": "for-001",
            "source": "station_depth_observation",
            "source_record_id": "record-2026-12-22-001",
            "observed_at": "2026-12-22T08:00:00+00:00",
        },
    }


def test_allows_traceable_observation_for_exact_piste():
    assert _has_observed_piste_initial_state(_piste(), _result()) is True


def test_rejects_synthetic_unobserved_prior():
    result = _result()
    result["initial_swe_status"] = "synthetic_unobserved_prior"
    assert _has_observed_piste_initial_state(_piste(), result) is False


def test_rejects_sector_level_observation():
    result = _result()
    result["initial_snow_observation"]["spatial_scope"] = "sector"
    assert _has_observed_piste_initial_state(_piste(), result) is False


def test_rejects_observation_for_another_piste():
    result = _result()
    result["initial_snow_observation"]["piste_id"] = "for-002"
    assert _has_observed_piste_initial_state(_piste(), result) is False


def test_rejects_untraceable_observation():
    result = _result()
    result["initial_snow_observation"]["source_record_id"] = None
    assert _has_observed_piste_initial_state(_piste(), result) is False


def test_rejects_missing_observation_metadata():
    result = _result()
    result["initial_snow_observation"] = None
    assert _has_observed_piste_initial_state(_piste(), result) is False
