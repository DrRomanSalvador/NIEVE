from collections import Counter
import numpy as np
from app.catalog import PISTES
from app.engine import simulate, HORIZONS, MODEL_VERSION, partition_precipitation


def _weather(temp=-4.0, precip=0.0, rain=0.0, snow=0.0, radiation=0.0):
    return [{"temperature_c": temp, "precip_mm": precip, "rain_mm": rain,
             "snowfall_cm": snow, "radiation_wm2": radiation} for _ in range(336)]


def test_catalog_is_official_sector_inventory_and_scope():
    assert len(PISTES) == 147
    assert {p.resort for p in PISTES} == {"formigal", "panticosa"}
    counts = Counter((p.resort, p.sector) for p in PISTES)
    assert counts[("formigal", "Tres Hombres–Sextas")] == 22
    assert counts[("formigal", "Izas–Sarrios")] == 34
    assert counts[("formigal", "Anayet")] == 29
    assert counts[("formigal", "Portalet")] == 16
    assert counts[("panticosa", "Sabocos")] == 16
    assert counts[("panticosa", "Petrosos")] == 30
    assert all(p.length_m is None and p.synthetic_geometry for p in PISTES)


def test_five_horizons_and_operational_separation():
    result = simulate(PISTES[0], _weather(), 120)
    assert set(result["horizons"]) == set(HORIZONS)
    assert result["model_version"] == MODEL_VERSION
    assert result["operational_open_probability"] is None
    assert result["operational_status"] == "unknown_no_official_feed"
    for horizon in result["horizons"].values():
        assert 0 <= horizon["physical_continuity_probability"] <= 1
        assert 0 <= horizon["ros_risk_probability"] <= 1
        assert horizon["swe_mm"]["p10"] <= horizon["swe_mm"]["p50"] <= horizon["swe_mm"]["p90"]
        assert horizon["snow_depth_cm"]["p10"] <= horizon["snow_depth_cm"]["p50"] <= horizon["snow_depth_cm"]["p90"]


def test_rain_on_snow_risk_rises_under_warm_rain():
    piste = PISTES[0]
    dry = simulate(piste, _weather(temp=-2), 160)
    wet = simulate(piste, _weather(temp=3, precip=8, rain=8, radiation=80), 160)
    assert wet["horizons"]["24h"]["ros_risk_probability"] > dry["horizons"]["24h"]["ros_risk_probability"]


def test_precipitation_phase_is_mass_bounded():
    air_temp = np.array([-5.0, 3.0, 0.0])
    solid, liquid = partition_precipitation(10.0, 7.0, 20.0, air_temp)
    assert np.all(solid >= 0)
    assert np.all(liquid >= 0)
    assert np.allclose(solid + liquid, 10.0)
    assert np.all(liquid >= 7.0)
    # Snowfall without total precipitation uses the documented fresh-snow density prior.
    solid_only, liquid_only = partition_precipitation(0.0, 0.0, 10.0, air_temp)
    assert np.allclose(solid_only, 10.0)
    assert np.allclose(liquid_only, 0.0)


def test_invalid_weather_length_fails_explicitly():
    try:
        simulate(PISTES[0], _weather()[:24], 100)
    except ValueError as exc:
        assert "336 hourly steps" in str(exc)
    else:
        raise AssertionError("Expected ValueError for incomplete horizon")
