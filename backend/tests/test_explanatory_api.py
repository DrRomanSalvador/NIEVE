from app import main
from app.catalog import PISTES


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
    assert factors["freezing_level_status"] == "not_requested_by_current_weather_adapter"
    assert factors["downscaling"]["status"] == "BLOCKED_UNVERIFIED_PISTE_ELEVATION"
    assert factors["downscaling"]["model_input"] is False
    assert factors["horizons"]["24h"]["hours_temperature_above_zero"] == 0
