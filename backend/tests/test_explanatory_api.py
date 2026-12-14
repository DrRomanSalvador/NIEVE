from app import main
from app.catalog import PISTES
from app.weather import _attach_snapshot, _extract_freezing_level_heights


def test_simulation_cache_does_not_depend_on_request_bundle(monkeypatch):
    main._RESULT_CACHE.clear()
    monkeypatch.setattr(main, "simulate", lambda *args, **kwargs: {"model_version": "test"})
    weather = [{
        "temperature_c": -2.0,
        "precip_mm": 0.0,
        "rain_mm": 0.0,
        "snowfall_cm": 0.0,
        "radiation_wm2": 0.0,
    }]
    result, cache_hit = main._simulate_cached(PISTES[0], weather, 3, None)
    assert result == {"model_version": "test"}
    assert cache_hit is False


def test_explanatory_factors_mark_unavailable_inputs_explicitly():
    weather_bundle = {
        "data": [{
            "time": "2026-12-14T00:00:00+00:00",
            "temperature_c": -2.0,
            "rain_mm": 0.0,
        }] * 336,
        "metadata": {
            "source": "open_meteo",
            "fetched_at": "2026-12-14T00:00:00+00:00",
        },
    }
    factors = main._build_explanatory_factors(weather_bundle, PISTES[0])
    assert factors["source"] == "open_meteo"
    assert factors["freezing_level_height_m"] is None
    assert factors["freezing_level_status"] == "unavailable"
    assert factors["downscaling"]["status"] == "BLOCKED_UNVERIFIED_PISTE_ELEVATION"
    assert factors["downscaling"]["model_input"] is False
    assert factors["horizons"]["24h"]["hours_temperature_above_zero"] == 0


def test_freezing_level_is_extracted_as_auxiliary_data():
    raw = {"freezing_level_height": [1800, None, float("nan"), 2100]}
    assert _extract_freezing_level_heights(raw, 4) == [1800.0, None, None, 2100.0]
    assert _extract_freezing_level_heights({}, 4) is None


def test_explanatory_factors_include_freezing_level_without_mutating_snapshot_rows():
    rows = [{
        "time": "2026-12-14T00:00:00+00:00",
        "temperature_c": -2.0,
        "rain_mm": 0.0,
    }] * 336
    factors = main._build_explanatory_factors({
        "data": rows,
        "metadata": {
            "source": "open_meteo",
            "fetched_at": "2026-12-14T00:00:00+00:00",
            "hourly_freezing_level_height_m": [1800.0, 1900.0] + [None] * 334,
            "freezing_level_status": "available",
        },
    }, PISTES[0])
    assert factors["freezing_level_height_m"] == 1800.0
    assert factors["freezing_level_status"] == "available"
    assert factors["horizons"]["24h"]["freezing_level_height_m_min"] == 1800.0
    assert factors["horizons"]["24h"]["freezing_level_height_m_max"] == 1900.0


def test_freezing_level_and_cell_elevation_sidecars_do_not_change_snapshot_hash():
    rows = [{
        "time": "2026-12-14T00:00:00+00:00",
        "temperature_c": -2.0,
        "precip_mm": 0.0,
        "rain_mm": 0.0,
        "snowfall_cm": 0.0,
        "wind_kmh": 10.0,
        "radiation_wm2": 0.0,
    }]
    base = _attach_snapshot({"data": rows, "metadata": {"source": "open_meteo"}}, 42.77, -0.36)
    with_sidecars = _attach_snapshot({
        "data": rows,
        "metadata": {
            "source": "open_meteo",
            "hourly_freezing_level_height_m": [1850.0],
            "weather_cell_altitude_m": 1720.0,
        },
    }, 42.77, -0.36)
    assert base["metadata"]["snapshot_sha256"] == with_sidecars["metadata"]["snapshot_sha256"]
    assert with_sidecars["metadata"]["hourly_freezing_level_height_m"] == [1850.0]
    assert with_sidecars["metadata"]["weather_cell_altitude_m"] == 1720.0
