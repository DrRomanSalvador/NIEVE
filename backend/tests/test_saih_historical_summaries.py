from app.saih_historical_summaries import saih_telenivometer_historical_summary


def test_saih_historical_summary_contains_panticosa_bachimana_sensor_statistics():
    result = saih_telenivometer_historical_summary()
    bachimana = next(item for item in result["stations"] if item["station_id"] == "N004")
    assert bachimana["municipality"] == "Panticosa"
    assert bachimana["coordinates_source"]["elevation_m"] == 2220
    assert bachimana["coordinates_source"]["datum_or_epsg"] == "ETRS89 / UTM zone 30N (EPSG:25830)"
    assert bachimana["coordinate_verification"]["status"] == "CROSS_CHECKED_BY_PUBLISHED_PAPER"
    annual = next(item for item in bachimana["periods"] if item["period_label"] == "Año anterior (2025)")
    assert annual["snow_depth_cm"]["mean"] == 98
    assert annual["snow_depth_cm"]["maximum"] == 187
    assert annual["swe_mm"]["mean"] == 173.56
    assert bachimana["provenance"]["independent_ground_observation"] is True
    assert bachimana["provenance"]["eligible_for_run_level_forecast_backtest"] is False


def test_saih_historical_summary_preserves_unverified_and_qc_limits():
    result = saih_telenivometer_historical_summary()
    canal_roya = next(item for item in result["stations"] if item["station_id"] == "N003")
    annual = next(item for item in canal_roya["periods"] if item["period_label"] == "Año anterior (2025)")
    assert "SNOW_DEPTH_MAXIMUM_OUTSIDE_EXPECTED_SNOW_SEASON_REVIEW_REQUIRED" in annual["quality_flags"]
    assert annual["snow_depth_cm"]["maximum_at"] == "2025-07-29T18:00:00"
    assert result["source_capture"]["live_access_verified_by_ci"] is False
    assert any("not raw time series" in item for item in result["limitations"])


def test_erhin_to_saih_station_crosswalk_is_not_promoted_without_identity_proof():
    result = saih_telenivometer_historical_summary()
    candidates = result["station_crosswalk_candidates"]
    bachimana = next(item for item in candidates if item["field_station_code"] == "6011")
    canal_roya = next(item for item in candidates if item["field_station_code"] == "5003")
    assert bachimana["match_status"] == "CANDIDATE_IDENTITY_UNVERIFIED"
    assert bachimana["eligible_for_backtest"] is False
    assert canal_roya["match_status"] == "REJECTED_ELEVATION_MISMATCH"
    assert canal_roya["eligible_for_backtest"] is False
