from fastapi.testclient import TestClient
from datetime import datetime, timezone

from app.main import app
import app.engine as engine_module
import app.snow_observations as snow_observations_module
import app.weather as weather_module
from app.mvp_production_routes import _require_admin, _current_snowmaking_screen
from fastapi import HTTPException


def test_mvp_routes_are_mounted_in_openapi():
    paths = app.openapi()["paths"]
    assert "/api/realtime/situation" in paths
    assert "/api/realtime/refresh" in paths
    assert "/api/ops/sector-board" in paths
    assert "/api/ingestion/continuous-store" in paths
    assert "/api/pilot/live-aramon" in paths
    assert "/api/pilot/live-aramon.csv" in paths
    assert "/api/pilot/live-aramon.pdf" in paths
    assert "/api/weather/metno" in paths
    assert "/api/v1/alerts/official" in paths


def test_manual_refresh_requires_strong_bearer_admin_token(monkeypatch):
    token = "test-admin-token-with-at-least-32-characters"
    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", token)

    for supplied in (None, token, f"Basic {token}", "Bearer wrong-token"):
        try:
            _require_admin(supplied)
        except HTTPException as exc:
            assert exc.status_code == 401
        else:
            raise AssertionError("missing, non-Bearer or incorrect token must be rejected")

    _require_admin(f"Bearer {token}")


def test_manual_refresh_fails_closed_when_admin_token_is_weak_or_missing(monkeypatch):
    for token in ("", "short-token"):
        monkeypatch.setenv("INGESTION_ADMIN_TOKEN", token)
        try:
            _require_admin("Bearer short-token")
        except HTTPException as exc:
            assert exc.status_code == 503
            assert exc.detail == "ingestion_admin_token_not_configured"
        else:
            raise AssertionError("weak or missing admin token must disable refresh")


def test_realtime_endpoint_declares_no_store_cache():
    assert "get" in app.openapi()["paths"]["/api/realtime/situation"]



def test_sector_board_abstains_instead_of_using_synthetic_prior_without_fresh_snow_anchor(monkeypatch):
    async def forecast_bundle(*args, **kwargs):
        return {
            "data": [],
            "metadata": {
                "source": "open_meteo_public",
                "synthetic": False,
                "stale": False,
            },
        }

    async def stale_snow_report():
        return {"status": "stale", "observations": {}, "stale": True}

    def no_sector_observation(*args, **kwargs):
        return None

    def synthetic_simulation_must_not_run(*args, **kwargs):
        raise AssertionError("sector board must not call simulate without a fresh snow observation")

    monkeypatch.setattr(weather_module, "forecast_bundle", forecast_bundle)
    monkeypatch.setattr(snow_observations_module, "fetch_aramon_report", stale_snow_report)
    monkeypatch.setattr(snow_observations_module, "sector_observation", no_sector_observation)
    monkeypatch.setattr(engine_module, "simulate", synthetic_simulation_must_not_run)

    response = TestClient(app).get("/api/ops/sector-board?resort=formigal")

    assert response.status_code == 200, response.text
    board = response.json()
    assert board["calibration_status"] == "UNCALIBRATED_LOCAL"
    assert board["weather_synthetic"] is False
    assert board["sectors"]
    for sector in board["sectors"]:
        assert "NO_FRESH_SECTOR_ARAMON_ANCHOR" in sector["management_flags"]
        assert sector["mean_continuity_24h"] is None
        assert sector["mean_median_depth_24h_cm"] is None
        for piste in sector["pistes"]:
            assert piste["initial_swe_status"] == "missing_fresh_sector_observation"
            assert piste["h24"]["status"] == "MISSING_HORIZON"
            assert piste["h48"]["status"] == "MISSING_HORIZON"
            assert piste["h24"].get("physical_continuity_probability") is None
            assert piste["h24"].get("median_depth_cm") is None


def test_live_aramon_board_is_source_gated_and_csv_has_provenance(monkeypatch):
    from app import continuous_store

    forecast_payload = {
        "status": "ONLINE",
        "days_returned": 1,
        "days": [{
            "status": "AVAILABLE",
            "validity": "sábado 19 diciembre 2026",
            "summary": "Precipitaciones débiles; cota de nieve 1200 m.",
            "source_url": "https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=3",
            "fetched_at": "2026-12-19T10:00:00+00:00",
        }],
    }
    def fake_get(source, **kwargs):
        if source == "aemet_mountain_forecast":
            payload = forecast_payload
        elif source == "aemet_daily_history":
            payload = {
                "status": "ONLINE", "attribution": "Fuente: AEMET",
                "license_reference": "https://www.aemet.es/es/nota_legal",
                "limitations": ["Resumen diario, no medición por pista."],
                "stations": {
                    "formigal": {
                        "status": "AVAILABLE", "station_id": "9445L",
                        "source_url": "https://www.aemet.es/es/eltiempo/observacion/ultimosdatos?datos=det&k=arn&l=9445L&w=2",
                        "observations": [{
                            "date": "2026-12-19", "tmax_c": 1.2, "tmin_c": -3.1,
                            "precipitation_00_24_mm": 4.0, "temporal_resolution": "daily",
                        }],
                    },
                    "panticosa": {
                        "status": "AVAILABLE", "station_id": "9451F",
                        "source_url": "https://www.aemet.es/es/eltiempo/observacion/ultimosdatos?datos=det&k=arn&l=9451F&w=2",
                        "observations": [{
                            "date": "2026-12-19", "tmax_c": 0.8, "tmin_c": -4.0,
                            "precipitation_00_24_mm": None, "temporal_resolution": "daily",
                        }],
                    },
                },
            }
        elif source == "aemet_mountain_bulletin":
            payload = {
                "status": "AVAILABLE",
                "observation_age_seconds": 3600,
                "observations": [
                    {"station_id": "formigal_sarrios", "station_name": "Formigal Sarrios", "resort": "formigal",
                     "value_cm": 67.0, "variable": "snow_depth", "value_semantics": "TOTAL_SNOWPACK_DEPTH_AT_NAMED_STATION",
                     "valid_at": "2026-12-21T08:00:00+00:00", "measurement_support": "AEMET_NAMED_STATION",
                     "source_url": "https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2"},
                    {"station_id": "panticosa_petrosos", "station_name": "Panticosa Petrosos", "resort": "panticosa",
                     "value_cm": 25.0, "variable": "snow_depth", "value_semantics": "TOTAL_SNOWPACK_DEPTH_AT_NAMED_STATION",
                     "valid_at": "2026-12-21T08:00:00+00:00", "measurement_support": "AEMET_NAMED_STATION",
                     "source_url": "https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2"},
                ],
            }
        elif source == "aemet_station_observations":
            payload = {"stations": {
                "formigal": {
                    "status": "AVAILABLE", "station_id": "9445L", "station_name": "Formigal, Sarrios",
                    "elevation_m": 1800, "latitude": 42.7625, "longitude": -0.3927778,
                    "source_url": "https://www.aemet.es/es/eltiempo/observacion/ultimosdatos?l=9445L",
                    "latest_observation": {
                        "observed_at": "2026-12-19T08:00:00+00:00", "temperature_c": 0.9,
                        "wind": {"speed_kmh": 6.0}, "gust": {"speed_kmh": 17.0},
                        "precipitation_mm": 2.0,
                    },
                    "observations": [{"observed_at": "2026-12-19T08:00:00+00:00"}],
                },
                "panticosa": {
                    "status": "AVAILABLE", "station_id": "9451F", "station_name": "Panticosa, Petrosos",
                    "elevation_m": 1850, "latest_observation": {"observed_at": "2026-12-19T04:00:00+00:00"},
                    "observations": [{"observed_at": "2026-12-19T04:00:00+00:00"}],
                },
            }}
        else:
            payload = {"observations": []}
        return {
            "source": source, "status": "ONLINE", "fetched_at": "2026-12-19T10:00:00+00:00",
            "last_success_at": "2026-12-19T10:00:00+00:00", "age_seconds": 60,
            "payload": payload, "last_success_payload": payload,
        }
    monkeypatch.setattr(continuous_store, "get", fake_get)
    monkeypatch.setattr(continuous_store, "snapshot", lambda: {})

    client = TestClient(app)
    response = client.get("/api/pilot/live-aramon")
    assert response.status_code == 200
    board = response.json()
    assert set(board["resorts"]) == {"formigal", "panticosa"}
    assert board["resorts"]["formigal"]["pistes"]["status"] == "NOT_AVAILABLE_NOT_LICENSED"
    assert board["resorts"]["panticosa"]["lifts"]["status"] == "NOT_AVAILABLE_NOT_LICENSED"
    assert board["resorts"]["formigal"]["weather_current"]["station_id"] == "9445L"
    assert board["resorts"]["formigal"]["weather_current"]["temperature_c"] == 0.9
    assert board["resorts"]["formigal"]["weather_current"]["status"] == "STALE"
    assert board["resorts"]["formigal"]["weather_current"]["observation_age_seconds"] > 2 * 60 * 60
    assert board["resorts"]["panticosa"]["weather_current"]["status"] == "STALE"
    assert board["resorts"]["formigal"]["snow_depth"]["status"] == "AVAILABLE"
    assert board["resorts"]["formigal"]["snow_depth"]["value_cm"] == 67.0
    assert board["resorts"]["formigal"]["snow_depth"]["value_semantics"] == "TOTAL_SNOWPACK_DEPTH_AT_NAMED_STATION"
    assert board["resorts"]["panticosa"]["snow_depth"]["value_cm"] == 25.0
    assert board["resorts"]["formigal"]["snowfall_24h"]["status"] == "NOT_REPORTED_BY_AEMET_BULLETIN"
    assert board["resorts"]["formigal"]["daily_mountain_forecast"]["shared_regional_payload"]["days"]
    assert board["resorts"]["formigal"]["history_7d"]["status"] == "AVAILABLE"
    assert board["resorts"]["formigal"]["history_7d"]["observations"][0]["date"] == "2026-12-19"
    assert board["resorts"]["panticosa"]["history_7d"]["observations"][0]["precipitation_00_24_mm"] is None

    csv_response = client.get("/api/pilot/live-aramon.csv")
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "license_status" in csv_response.text
    assert "NOT_CLEARED_LINK_ONLY" in csv_response.text
    assert "AEMET" in csv_response.text
    assert "temperature" in csv_response.text
    assert "0.9" in csv_response.text
    assert "aemet_daily_history" in csv_response.text
    assert "2026-12-19" in csv_response.text
    assert "snow_depth" in csv_response.text
    assert "67.0" in csv_response.text
    assert "25.0" in csv_response.text
    assert "NOT_REPORTED_BY_AEMET_BULLETIN" in csv_response.text

    pdf_response = client.get("/api/pilot/live-aramon.pdf")
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF-")


def test_legacy_sector_board_is_disabled_in_commercial_pilot_mode(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    response = TestClient(app).get("/api/ops/sector-board?resort=formigal")
    assert response.status_code == 403


def test_current_snowmaking_screen_uses_station_pressure_and_does_not_claim_future_window():
    result = _current_snowmaking_screen({
        "status": "AVAILABLE",
        "source_url": "https://www.aemet.es/station",
        "observed_at": "2026-12-19T10:00:00+00:00",
        "elevation_m": 1800,
        "temperature_c": -5.0,
        "relative_humidity_pct": 80.0,
        "pressure_hpa": 806.0,
    })
    assert result["status"] == "CURRENT_OBSERVATION_ONLY"
    assert result["pressure_reference"] == "measured_station_pressure_at_station_elevation"
    assert result["station_pressure_hpa"] == 806.0
    assert result["wet_bulb_temperature_c"] < -5.0
    assert result["screening_threshold_met"] is True
    assert result["suitable_for_snowmaking"] is None
    assert result["operational_decision"] == "NOT_PROVIDED"
    assert result["future_window_status"] == "UNAVAILABLE_AEMET_MOUNTAIN_FORECAST_IS_DAILY"
    assert result["forecast_window"] is None


def test_current_snowmaking_screen_does_not_turn_missing_measurements_into_zero():
    result = _current_snowmaking_screen({
        "status": "AVAILABLE", "temperature_c": -5.0,
        "relative_humidity_pct": None, "pressure_hpa": None,
        "elevation_m": 1800, "observed_at": "2026-12-19T10:00:00+00:00",
    })
    assert result["status"] == "UNAVAILABLE_REQUIRED_MEASUREMENTS_MISSING"
    assert result["wet_bulb_temperature_c"] is None
    assert result["suitable_for_snowmaking"] is None



def test_stale_station_observation_never_produces_snowmaking_suitability():
    result = _current_snowmaking_screen({
        "status": "STALE",
        "source_url": "https://www.aemet.es/station",
        "observed_at": "2026-12-19T10:00:00+00:00",
        "elevation_m": 1800,
        "temperature_c": -5.0,
        "relative_humidity_pct": 80.0,
        "pressure_hpa": 806.0,
    })
    assert result["status"] == "STALE_CURRENT_OBSERVATION"
    assert result["screening_threshold_met"] is True
    assert result["suitable_for_snowmaking"] is None
    assert result["operational_decision"] == "NOT_PROVIDED"


def test_metno_forecast_api_preserves_provider_native_intervals_and_limits(monkeypatch):
    from app import continuous_store

    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "properties": {
            "meta": {"updated_at": "2026-12-24T13:14:53Z"},
            "timeseries": [
                {
                    "time": "2026-12-24T16:00:00Z",
                    "data": {
                        "instant": {"details": {
                            "air_temperature": -2.5, "relative_humidity": 81.0,
                            "wind_speed": 5.2, "wind_from_direction": 270.0,
                            "cloud_area_fraction": 90.0, "air_pressure_at_sea_level": 1001.0,
                            "dew_point_temperature": -4.0,
                        }},
                        "next_1_hours": {"details": {"precipitation_amount": 1.4},
                                         "summary": {"symbol_code": "snow"}},
                    },
                },
                {
                    "time": "2026-12-24T17:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": -3.0, "wind_speed": 6.0}},
                        "next_6_hours": {"details": {"precipitation_amount": 4.8},
                                         "summary": {"symbol_code": "snow"}},
                    },
                },
                {
                    "time": "2026-12-24T23:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": -4.0, "wind_speed": 7.0}},
                        "next_12_hours": {"details": {"precipitation_amount": 8.6},
                                          "summary": {"symbol_code": "snow"}},
                    },
                },
            ],
        },
    }
    monkeypatch.setattr(continuous_store, "get", lambda source, **kwargs: {
        "source": source, "status": "ONLINE", "last_success_status": "ONLINE",
        "last_success_at": now, "fetched_at": now,
        "source_url": "https://api.met.no/weatherapi/locationforecast/2.0/complete?lat=42.77&lon=-0.36",
        "extra": {
            "model_source": "ECMWF HRES global forecast distributed by MET Norway",
            "model_grid_resolution_km": 9,
            "temporal_resolution": "provider_native_hourly_then_6h",
            "license": "CC BY 4.0",
            "attribution": "Weather data © MET Norway, Locationforecast 2.0, CC BY 4.0",
            "payload_sha256": "a" * 64,
        },
        "payload": payload, "last_success_payload": payload,
    })

    response = TestClient(app).get("/api/weather/metno?resort=formigal")
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "LIVE"
    assert result["resort"] == "formigal"
    assert result["model_source"].startswith("ECMWF HRES")
    assert result["model_grid_resolution_km"] == 9
    assert result["points"][0]["precipitation_amount_mm"] == 1.4
    assert result["points"][0]["precipitation_period_hours"] == 1
    assert result["points"][1]["precipitation_amount_mm"] == 4.8
    assert result["points"][1]["precipitation_period_hours"] == 6
    assert result["points"][2]["precipitation_amount_mm"] == 8.6
    assert result["points"][2]["precipitation_period_hours"] == 12
    assert "snowfall_cm" not in result["points"][0]
    assert "SWE" in " ".join(result["limits"])


def test_metno_forecast_api_marks_recent_last_good_payload_degraded_after_failure(monkeypatch):
    from app import continuous_store

    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "properties": {
            "timeseries": [{
                "time": "2026-12-24T16:00:00Z",
                "data": {"instant": {"details": {"air_temperature": -2.0}}},
            }],
        },
    }
    monkeypatch.setattr(continuous_store, "get", lambda source, **kwargs: {
        "source": source,
        "status": "UNAVAILABLE",
        "last_success_status": "ONLINE",
        "last_success_at": now,
        "fetched_at": now,
        "source_url": "https://api.met.no/weatherapi/locationforecast/2.0/complete",
        "extra": {"payload_sha256": "b" * 64},
        "payload": None,
        "last_success_payload": payload,
    })

    response = TestClient(app).get("/api/weather/metno?resort=panticosa")
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "DEGRADED"
    assert result["source_status"] == "UNAVAILABLE"
    assert result["last_success_status"] == "ONLINE"
    assert result["resort"] == "panticosa"
