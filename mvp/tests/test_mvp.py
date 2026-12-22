from __future__ import annotations

import asyncio
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import server


@pytest.fixture(autouse=True)
def accept_metno_terms_for_unit_tests(monkeypatch):
    monkeypatch.setenv("METNO_TERMS_ACCEPTED", "true")


def metno_payload(hours: int = 200) -> dict:
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    timeseries = []
    for index in range(hours):
        stamp = start + timedelta(hours=index)
        timeseries.append({
            "time": stamp.isoformat().replace("+00:00", "Z"),
            "data": {
                "instant": {"details": {
                    "air_temperature": -3.0,
                    "relative_humidity": 80.0,
                    "wind_speed": 5.0,
                    "wind_speed_of_gust": 12.0,
                    "air_pressure_at_sea_level": 1015.0,
                    "cloud_area_fraction": 60.0,
                }},
                "next_1_hours": {"summary": {"symbol_code": "snow"}, "details": {"precipitation_amount": 1.5}},
            },
        })
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-0.3593, 42.7771, 1800]}, "properties": {"meta": {"updated_at": datetime.now(timezone.utc).isoformat(), "units": {"air_temperature": "celsius", "relative_humidity": "%", "wind_speed": "m/s", "wind_speed_of_gust": "m/s", "precipitation_amount": "mm", "air_pressure_at_sea_level": "hPa", "cloud_area_fraction": "%"}}, "timeseries": timeseries}}


def valid_products() -> dict:
    generated = "2026-12-20T00:00:00Z"
    return {
        "conditions": {"schema_version": "1.0", "generated_at": generated, "status": "AVAILABLE", "areas": {"Formigal": {"temperature_c": -2.0}}, "reason": None},
        "forecast": {"schema_version": "1.0", "generated_at": generated, "status": "AVAILABLE", "areas": {"Formigal": {"rows": [{"valid_at": generated}], "horizon_days": 9}, "Panticosa": {"rows": [{"valid_at": generated}], "horizon_days": 9}}, "horizon_days": 9, "reason": None},
        "map": {"schema_version": "1.0", "generated_at": generated, "status": "AVAILABLE", "centres": [{"name": "Formigal"}, {"name": "Panticosa"}], "features": [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[-0.3, 42.7], [-0.301, 42.701]]}, "properties": {"source": "fixture"}}], "feature_count": 1, "reason": None},
        "history": {"schema_version": "1.0", "generated_at": generated, "status": "PARTIAL", "items": [], "reason": "Solo existe una captura."},
        "alerts": {"schema_version": "1.0", "generated_at": generated, "status": "EVALUATED", "alerts": [], "maximum_window_hours": 24, "reason": None},
        "comparison": {"schema_version": "1.0", "generated_at": generated, "status": "AVAILABLE", "areas": {}, "reason": None},
        "planner": {"schema_version": "1.0", "generated_at": generated, "status": "AVAILABLE", "areas": {}, "reason": None},
        "reliability": {"schema_version": "1.0", "generated_at": generated, "status": "PARTIAL", "sources": [], "reason": "Algunas fuentes están bloqueadas."},
    }


def test_metno_parser_converts_wind_and_preserves_precipitation_units():
    rows = server.parse_metno(metno_payload(10))
    assert rows[0]["precipitation_mm"] == 1.5
    assert rows[0]["wind_speed_kmh"] == 18.0
    assert rows[0]["wind_gust_kmh"] == pytest.approx(43.2)
    assert rows[0]["snow_depth_cm"] is None
    assert rows[0]["snowfall_cm"] is None
    assert rows[0]["data_type"] == "forecast_not_observation"


def test_forecast_horizon_requires_at_least_seven_days():
    products = valid_products()
    products["forecast"]["horizon_days"] = 6
    with pytest.raises(ValueError, match="forecast_horizon_less_than_7_days"):
        server.validate_contracts(products)


def test_alerts_are_bounded_to_24_hours():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = []
    for index in range(40):
        rows.append({
            "valid_at": (start + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
            "precipitation_mm": 1.0,
            "precipitation_period_hours": 1,
            "wind_gust_kmh": 70.0,
            "wet_bulb_c": -1.0,
        })
    result = server.make_alerts({"Formigal": {"rows": rows, "source": "fixture"}}, "2026-12-20T00:00:00Z")
    assert result["maximum_window_hours"] == 24
    assert result["uncertainty"]["status"] == "NOT_QUANTIFIED"
    assert all(item["window_hours"] <= 24 for item in result["alerts"])
    assert all(item["horizon"] == "24h" for item in result["alerts"])


def test_planner_abstains_without_two_hourly_endpoints():
    rows = [{"valid_at": "2026-12-20T00:00:00Z", "wet_bulb_c": -1.0, "precipitation_period_hours": 1}]
    result = server.make_planner({"Formigal": {"rows": rows, "source": "fixture"}}, "2026-12-20T00:00:00Z")
    item = result["areas"]["Formigal"]
    assert item["favourable_forecast_hours_screening"] is None
    assert item["status"] == "INSUFFICIENT_HOURLY_COVERAGE"
    assert item["reason"]


def test_all_eight_contracts_validate_and_utf8_publish_is_atomic(tmp_path, monkeypatch):
    products = valid_products()
    products["reliability"]["sources"] = [{"id": "MET_NORWAY", "name": "MET Norway", "status": "available", "last_ok": "2026-12-20T00:00:00Z"}]
    products["reliability"]["blocked_sources"] = [{"id": "aemet", "name": "AEMET", "status": "blocked", "last_ok": None, "reason": "Sin clave"}]
    products["reliability"]["source_status"] = products["reliability"]["sources"] + products["reliability"]["blocked_sources"]
    monkeypatch.setattr(server, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(server, "CURRENT_DIR", tmp_path / "current")
    server.publish_atomic(products)
    assert len(list((tmp_path / "current").glob("*.json"))) == 8
    text = (tmp_path / "current" / "reliability.json").read_text(encoding="utf-8")
    assert "Sin clave" in text
    assert "Ã" not in text
    published = json.loads(text)
    assert published["blocked_sources"][0]["status"] == "blocked"
    assert all(item["id"] != "aemet" for item in published["sources"])


def test_contract_validator_rejects_empty_forecast():
    products = valid_products()
    products["forecast"]["areas"] = {"Formigal": {"rows": [], "horizon_days": 0}, "Panticosa": {"rows": [], "horizon_days": 0}}
    with pytest.raises(ValueError, match="forecast_missing_resort_rows"):
        server.validate_contracts(products)


def test_map_requires_both_resorts():
    products = valid_products()
    products["map"]["centres"] = [{"name": "Formigal"}]
    with pytest.raises(ValueError, match="map_requires_both_resorts"):
        server.validate_contracts(products)


def test_mobile_interface_has_ten_panels_and_pdf_action():
    html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
    assert html.count('<button data-tab="') == 10
    assert 'name="viewport"' in html
    assert 'id="print-report"' in html
    assert "window.print()" in html
    assert 'history.replaceState(null,"","#"+b.dataset.tab)' in html
    assert 'fetch("/api/contracts"' in html
    assert "1800" in html
    assert "sin dato" in html
    assert "renderReliability" in html
    assert "Fuentes consultadas" in html
    assert "Fuentes bloqueadas" in html
    assert "source_status" in html
    assert ".source-badge.available" in html
    assert ".source-badge.stale" in html
    assert ".source-badge.blocked" in html
    assert ".source-badge.error" in html
    assert "function renderValue" in html
    assert "function renderPrintDocument" in html
    assert "Resumen por estación" in html
    assert "Próximas 24 horas" in html
    assert "setInterval" in html
    assert "./data/current/" in html
    assert "precipitation_coverage_status" in html
    assert "@page{size:A4 portrait" in html
    assert "JSON.stringify(contracts)" not in html
    assert "window.__NIEVE_DATA__" not in html
    assert "Ã" not in html


def test_refresh_pipeline_publishes_all_contracts_atomically(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(server, "CURRENT_DIR", tmp_path / "current")
    monkeypatch.setattr(server, "HISTORY_DIR", tmp_path / "snapshots")

    async def metno(_client, _area, *, cached_bundle=None):
        altitude = server.AREAS[_area].get("elevation_m") or 1850
        rows = server.parse_metno(metno_payload(200), altitude_m=altitude)
        stamp = server.now_utc()
        return {
            "rows": rows,
            "retrieved_at": stamp,
            "model_updated_at": stamp,
            "requested_point": {
                "latitude": server.AREAS[_area]["latitude"],
                "longitude": server.AREAS[_area]["longitude"],
                "altitude_m": altitude,
                "altitude_source": server.AREAS[_area].get("elevation_source") or "MET Norway model grid elevation",
            },
            "source": "MET Norway",
            "source_url": server.METNO_URL,
            "horizon_days": 9,
            "freshness": "LIVE",
        }

    async def elevation(_client):
        return ({"status": "AVAILABLE", "source": "OpenTopoData", "source_url": server.OPENTOPO_URL, "retrieved_at": "2026-12-20T00:00:00Z", "elevation_m": {"Formigal": 1500, "Panticosa": 1200}}, None)

    async def overpass(_client):
        return ({"status": "AVAILABLE", "source": "Overpass", "source_url": server.OVERPASS_URL, "retrieved_at": "2026-12-20T00:00:00Z", "features": [], "feature_count": 0, "reason": "No features in fixture."}, None)

    monkeypatch.setattr(server, "fetch_metno", metno)
    monkeypatch.setattr(server, "fetch_elevations", elevation)
    monkeypatch.setattr(server, "fetch_overpass", overpass)

    result = asyncio.run(server.refresh_all())
    assert result["status"] == "SUCCESS"
    assert result["contracts"] == list(server.CONTRACTS)
    assert result["forecast_rows"] == 400
    assert len(list((tmp_path / "current").glob("*.json"))) == 8
    snapshot_files = list((tmp_path / "snapshots").glob("*.json"))
    assert len(snapshot_files) == 1
    snapshot = json.loads(snapshot_files[0].read_text(encoding="utf-8"))
    assert snapshot["alerts"]["uncertainty"]["status"] == "NOT_QUANTIFIED"
    history = server.read_contract("history")
    assert history["items"][0]["alert_status"] in {"EVALUATED", "PARTIAL", "STALE"}
    assert history["items"][0]["alert_count"] == len(snapshot["alerts"]["alerts"])
    assert server.readiness_snapshot()["data_ready"] is True, json.dumps(server.readiness_snapshot(), sort_keys=True)


def test_osm_map_xml_parser_reconstructs_piste_and_aerialway_lines():
    payload = b"""<osm version="0.6">
      <node id="1" lat="42.7000" lon="-0.3000"/>
      <node id="2" lat="42.7010" lon="-0.3010"/>
      <node id="3" lat="42.7020" lon="-0.3020"/>
      <way id="10"><nd ref="1"/><nd ref="2"/><tag k="piste:type" v="downhill"/><tag k="name" v="Pista de prueba"/></way>
      <way id="11"><nd ref="2"/><nd ref="3"/><tag k="aerialway" v="chair_lift"/><tag k="name" v="Remonte de prueba"/></way>
    </osm>"""
    features = server.parse_osm_map_xml(payload, "Panticosa")
    assert len(features) == 2
    assert features[0]["geometry"]["type"] == "LineString"
    assert features[0]["properties"]["piste_type"] == "downhill"
    assert features[1]["properties"]["aerialway"] == "chair_lift"
    assert all(feature["properties"]["resort"] == "Panticosa" for feature in features)


def test_overpass_failure_uses_bounded_osm_map_api_fallback():
    payload = b"""<osm version="0.6">
      <node id="1" lat="42.7000" lon="-0.3000"/>
      <node id="2" lat="42.7010" lon="-0.3010"/>
      <node id="3" lat="42.7020" lon="-0.3020"/>
      <way id="10"><nd ref="1"/><nd ref="2"/><tag k="piste:type" v="downhill"/></way>
      <way id="11"><nd ref="2"/><nd ref="3"/><tag k="aerialway" v="chair_lift"/></way>
    </osm>"""

    class Response:
        content = payload

        def raise_for_status(self):
            return None

    class Client:
        async def post(self, *args, **kwargs):
            raise RuntimeError("Overpass HTTP 502 capacity")

        async def get(self, *args, **kwargs):
            return Response()

    result, error = asyncio.run(server.fetch_overpass(Client()))
    assert error is None
    assert result["status"] == "AVAILABLE"
    assert result["fallback_source"] == "OPENSTREETMAP_MAP_API"
    assert result["overpass_state"] == "PARTIAL"
    assert result["feature_counts_by_area"] == {"Formigal": 2, "Panticosa": 2}
    assert result["feature_count"] == 4
    assert result["fallback_reason"]



def test_met_norway_age_ten_minutes_is_available():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {"id": "MET_NORWAY", "name": "MET Norway", "state": "LIVE", "retrieved_at": (now - timedelta(minutes=10)).isoformat(), "freshness_minutes": server.MAX_MODEL_AGE_MINUTES}
    assert server.classify_source_status(record, now)["status"] == "available"


def test_met_norway_age_thirteen_hours_is_stale():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {"id": "MET_NORWAY", "name": "MET Norway", "state": "LIVE", "retrieved_at": (now - timedelta(minutes=750)).isoformat(), "freshness_minutes": server.MAX_MODEL_AGE_MINUTES}
    assert server.classify_source_status(record, now)["status"] == "stale"


def metno_sources(last_ok: str, second_state: str = "LIVE") -> list[dict]:
    return [
        {"id": "met_norway_formigal", "name": "MET Norway · Formigal", "state": "LIVE", "retrieved_at": last_ok, "freshness_minutes": 180},
        {"id": "met_norway_panticosa", "name": "MET Norway · Panticosa", "state": second_state, "retrieved_at": last_ok, "freshness_minutes": 180},
    ]

def complete_forecast_coverage() -> dict:
    return {
        "area_row_counts": {"Formigal": 60, "Panticosa": 60},
        "area_horizons": {"Formigal": 9, "Panticosa": 9},
        "area_variable_counts": {
            area: {
                "temperature_c": 60,
                "relative_humidity_pct": 60,
                "wind_speed_kmh": 60,
                "wind_gust_kmh": 60,
                "wet_bulb_c": 60,
                "precipitation_mm": 60,
            }
            for area in ("Formigal", "Panticosa")
        },
    }


def test_reliability_marks_fresh_cached_model_partial_after_transient_retrieval_error():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=30)).isoformat()
    active = metno_sources(last_ok)
    active[0]["state"] = "ERROR"
    active[0]["reason"] = "HTTP 503 during latest retrieval"
    result = server.build_reliability_contract(
        active, 120, last_ok, now.isoformat(), now, **complete_forecast_coverage()
    )
    assert result["forecast"]["status"] == "partial"
    assert result["forecast"]["reason"] and "fresh last-good model" in result["forecast"]["reason"]
    assert result["source_status"][0]["status"] == "error"


def test_forecast_zero_rows_is_error_and_120_rows_age_thirty_minutes_is_available():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=30)).isoformat()
    active = metno_sources(last_ok)
    empty = server.build_reliability_contract(active, 0, last_ok, now.isoformat(), now, **complete_forecast_coverage())
    valid = server.build_reliability_contract(active, 120, last_ok, now.isoformat(), now, **complete_forecast_coverage())
    assert empty["forecast"]["status"] == "error"
    assert valid["forecast"]["status"] == "available"
    assert valid["forecast"]["rows"] == 120


def test_forecast_is_partial_when_one_resort_has_fresh_last_good_model_after_failed_retrieval():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=10)).isoformat()
    result = server.build_reliability_contract(metno_sources(last_ok, "ERROR"), 120, last_ok, now.isoformat(), now, **complete_forecast_coverage())
    assert result["forecast"]["status"] == "partial"
    assert "fresh last-good model" in result["forecast"]["reason"]


def test_forecast_is_stale_when_one_resort_uses_a_fallback_snapshot():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=10)).isoformat()
    result = server.build_reliability_contract(metno_sources(last_ok, "STALE"), 120, last_ok, now.isoformat(), now, **complete_forecast_coverage())
    assert result["forecast"]["status"] == "stale"
    assert result["forecast"]["reason"]


def test_forecast_rejects_underpopulated_resort_even_when_total_rows_exceed_100():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=10)).isoformat()
    result = server.build_reliability_contract(
        metno_sources(last_ok),
        120,
        last_ok,
        now.isoformat(),
        now,
        area_row_counts={"Formigal": 110, "Panticosa": 10},
        area_horizons={"Formigal": 9, "Panticosa": 9},
    )
    assert result["forecast"]["status"] == "error"
    assert "24 rows" in result["forecast"]["reason"]


def test_forecast_rejects_short_horizon_for_one_resort():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=10)).isoformat()
    result = server.build_reliability_contract(
        metno_sources(last_ok),
        120,
        last_ok,
        now.isoformat(),
        now,
        area_row_counts={"Formigal": 60, "Panticosa": 60},
        area_horizons={"Formigal": 9, "Panticosa": 6},
    )
    assert result["forecast"]["status"] == "error"
    assert "7 forecast days" in result["forecast"]["reason"]


def test_source_catalog_separates_blocked_and_unintegrated_sources():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    last_ok = (now - timedelta(minutes=10)).isoformat()
    active = metno_sources(last_ok)
    result = server.build_reliability_contract(active, 120, last_ok, now.isoformat(), now, **complete_forecast_coverage())
    blocked_ids = {item["id"] for item in result["blocked_sources"]}
    pending = {item["id"]: item for item in result["not_integrated_sources"]}
    active_ids = {item["id"] for item in result["sources"]}
    assert blocked_ids == {"formigal_weather"}
    assert {"aemet", "saih", "sentinel", "ecmwf", "open_meteo"} <= set(pending)
    assert not (blocked_ids & active_ids)
    assert not (set(pending) & active_ids)
    assert all(item["status"] == "blocked" for item in result["blocked_sources"])
    assert all(item["status"] == "disabled" for item in pending.values())
    assert "non-commercial scope" in pending["open_meteo"]["reason"]



def install_ready_contracts(
    monkeypatch, tmp_path, *,
    formigal_rows=60, panticosa_rows=60,
    formigal_days=9, panticosa_days=9,
    formigal_daily=9, panticosa_daily=9,
):
    monkeypatch.setattr(server, "CURRENT_DIR", tmp_path)
    for name in server.CONTRACTS:
        (tmp_path / f"{name}.json").write_text("{}", encoding="utf-8")

    stamp = server.now_utc()
    required = {
        "temperature_c": 24,
        "relative_humidity_pct": 24,
        "wind_speed_kmh": 24,
        "wet_bulb_c": 24,
        "precipitation_mm": 12,
    }

    def rows(count):
        return [{
            "valid_at": (datetime.now(timezone.utc) + timedelta(hours=index if index < 24 else 24 + (index - 24) * 6)).isoformat(),
            "temperature_c": -2.0,
            "relative_humidity_pct": 80.0,
            "wind_speed_kmh": 20.0,
            "wet_bulb_c": -3.0,
            "precipitation_mm": 1.0,
        } for index in range(count)]

    formigal_forecast_rows = rows(formigal_rows)
    panticosa_forecast_rows = rows(panticosa_rows)
    contracts = {
        "forecast": {
            "horizon_days": min(formigal_days, panticosa_days),
            "areas": {
                "Formigal": {"rows": formigal_forecast_rows, "freshness": "LIVE", "model_updated_at": stamp, "horizon_days": formigal_days},
                "Panticosa": {"rows": panticosa_forecast_rows, "freshness": "LIVE", "model_updated_at": stamp, "horizon_days": panticosa_days},
            },
            "daily": {
                "Formigal": [{} for _ in range(formigal_daily)],
                "Panticosa": [{} for _ in range(panticosa_daily)],
            },
        },
        "reliability": {
            "forecast": {
                "status": "available" if formigal_rows >= 24 and panticosa_rows >= 24 else "error",
                "area_row_counts": {"Formigal": formigal_rows, "Panticosa": panticosa_rows},
                "area_horizons_days": {"Formigal": formigal_days, "Panticosa": panticosa_days},
                "required_variable_counts": required,
                "area_variable_counts": {
                    "Formigal": {field: formigal_rows for field in required},
                    "Panticosa": {field: panticosa_rows for field in required},
                },
            },
            "source_status": [
                {"id": "met_norway_formigal", "status": "available"},
                {"id": "met_norway_panticosa", "status": "available"},
            ],
        },
    }
    for name in server.CONTRACTS:
        (tmp_path / f"{name}.json").write_text(json.dumps(contracts.get(name, {})), encoding="utf-8")


def test_health_is_liveness_and_returns_200_without_forecast_data(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "CURRENT_DIR", tmp_path)
    monkeypatch.setattr(server, "read_contract", lambda name: (_ for _ in ()).throw(FileNotFoundError(name)))

    result = asyncio.run(server.health())
    payload = json.loads(result.body)

    assert result.status_code == 200
    assert payload["status"] == "ok"
    assert payload["data_ready"] is False


def test_ready_allows_fresh_last_good_model_after_transient_source_error(monkeypatch, tmp_path):
    install_ready_contracts(monkeypatch, tmp_path)
    path = tmp_path / "reliability.json"
    reliability = json.loads(path.read_text(encoding="utf-8"))
    reliability["source_status"][0]["status"] = "error"
    reliability["source_status"][0]["reason"] = "HTTP 503 during latest retrieval"
    path.write_text(json.dumps(reliability), encoding="utf-8")

    payload = server.readiness_snapshot()

    assert payload["data_ready"] is True
    assert payload["publication_status"] == "AVAILABLE_WITH_WARNINGS"
    assert payload["ready_areas"] == ["Formigal", "Panticosa"]
    assert payload["area_warnings"]["Formigal"] == ["latest_retrieval_failed_using_fresh_cached_model"]
    assert payload["area_warnings"]["Panticosa"] == []
    assert "latest provider retrieval errors remain visible for: Formigal" in payload["readiness_reason"]


def test_ready_returns_200_only_with_complete_resort_coverage(monkeypatch, tmp_path):
    install_ready_contracts(monkeypatch, tmp_path)

    result = asyncio.run(server.ready())
    payload = json.loads(result.body)

    assert result.status_code == 200
    assert payload["status"] == "available"
    assert payload["data_ready"] is True


def test_ready_publishes_one_resort_when_the_other_is_underpopulated(monkeypatch, tmp_path):
    install_ready_contracts(monkeypatch, tmp_path, panticosa_rows=12)

    result = asyncio.run(server.ready())
    payload = json.loads(result.body)

    assert result.status_code == 200
    assert payload["status"] == "partial"
    assert payload["data_ready"] is True
    assert payload["ready_areas"] == ["Formigal"]
    assert "insufficient_temperature_c_coverage" in payload["blocked_areas"]["Panticosa"]


def test_ready_publishes_one_resort_when_the_other_daily_coverage_is_incomplete(monkeypatch, tmp_path):
    install_ready_contracts(monkeypatch, tmp_path, panticosa_daily=5)

    result = asyncio.run(server.ready())
    payload = json.loads(result.body)

    assert result.status_code == 200
    assert payload["status"] == "partial"
    assert payload["ready_areas"] == ["Formigal"]


def test_ready_returns_503_when_no_resort_meets_independent_gate(monkeypatch, tmp_path):
    install_ready_contracts(monkeypatch, tmp_path, formigal_rows=12, panticosa_rows=12)

    result = asyncio.run(server.ready())
    payload = json.loads(result.body)

    assert result.status_code == 503
    assert payload["status"] == "not_ready"
    assert payload["data_ready"] is False


def test_metno_parser_rejects_timezone_naive_forecast_timestamps():
    payload = {"properties": {"timeseries": [{
        "time": "2026-12-20T00:00:00",
        "data": {"instant": {"details": {"air_temperature": -2.0}}},
    }]}}
    with pytest.raises(ValueError, match="zero usable forecast rows"):
        server.parse_metno(payload)


def test_daily_precipitation_is_null_when_calendar_day_coverage_is_incomplete():
    start = datetime(2026, 12, 20, 1, tzinfo=timezone.utc)
    rows = [{
        "valid_at": (start + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
        "temperature_c": -2.0,
        "precipitation_mm": 1.0,
        "precipitation_period_hours": 1,
    } for index in range(23)]
    result = server.daily_summary(rows)[0]
    assert result["precipitation_mm_sum_of_forecast_intervals"] is None
    assert result["precipitation_coverage_status"] == "PARTIAL"
    assert result["temperature_sample_count"] == 23
    assert result["temperature_coverage_status"] == "SAMPLED_NOT_COMPLETE_DAILY_EXTREMA"
    assert result["precipitation_coverage_hours"] == 23.0


def test_daily_precipitation_is_published_only_with_complete_24h_coverage():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = [{
        "valid_at": (start + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
        "temperature_c": -2.0,
        "precipitation_mm": 1.0,
        "precipitation_period_hours": 1,
    } for index in range(24)]
    result = server.daily_summary(rows)[0]
    assert result["precipitation_mm_sum_of_forecast_intervals"] == 24.0
    assert result["precipitation_coverage_status"] == "COMPLETE"
    assert result["precipitation_coverage_hours"] == 24.0


def test_planner_counts_only_contiguous_hourly_favourable_intervals():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = [{
        "valid_at": (start + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
        "wet_bulb_c": -3.0,
        "precipitation_period_hours": 6,
    } for index in range(5)]
    result = server.make_planner({"Formigal": {"rows": rows, "source": "fixture"}}, "2026-12-20T00:00:00Z")
    item = result["areas"]["Formigal"]
    assert item["favourable_forecast_hours_screening"] == 4
    assert item["evaluated_hourly_intervals"] == 4
    assert item["threshold_status"] == "UNVALIDATED_DEFAULT"
    assert result["source"] == "MET Norway Locationforecast 2.0"
    assert result["source_url"] == server.METNO_URL


def test_planner_abstains_when_forecast_is_stale():
    rows = [{"valid_at": "2026-12-20T00:00:00Z", "wet_bulb_c": -5.0}]
    result = server.make_planner({"Formigal": {"rows": rows, "freshness": "STALE"}}, "2026-12-20T00:00:00Z")
    item = result["areas"]["Formigal"]
    assert item["status"] == "STALE"
    assert item["favourable_forecast_hours_screening"] is None
    assert result["status"] == "PARTIAL"


def test_alerts_do_not_emit_from_stale_fallback_forecasts():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = [{
        "valid_at": (start + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
        "precipitation_mm": 2.0,
        "precipitation_period_hours": 1,
        "wind_gust_kmh": 90.0,
    } for index in range(24)]
    result = server.make_alerts({"Formigal": {"rows": rows, "freshness": "STALE"}}, "2026-12-20T00:00:00Z")
    assert result["alerts"] == []
    assert result["status"] == "STALE"
    assert "forecast_stale" in result["reason"]


def test_manual_refresh_is_disabled_without_configured_token(monkeypatch):
    from fastapi import HTTPException
    monkeypatch.setattr(server, "REFRESH_TOKEN", "")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.manual_refresh(None))
    assert exc.value.status_code == 404
    assert exc.value.detail == "manual_refresh_disabled"


def test_manual_refresh_rejects_wrong_token(monkeypatch):
    from fastapi import HTTPException
    monkeypatch.setattr(server, "REFRESH_TOKEN", "correct-token")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.manual_refresh("wrong-token"))
    assert exc.value.status_code == 403
    assert exc.value.detail == "refresh_forbidden"


def test_source_registry_classifies_thirteen_hour_metno_record_stale():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {
        "id": "MET_NORWAY",
        "name": "MET Norway",
        "state": "LIVE",
        "retrieved_at": (now - timedelta(minutes=750)).isoformat(),
        "freshness_minutes": server.MAX_MODEL_AGE_MINUTES,
    }
    assert server.classify_source_status(record, now)["status"] == "stale"


def test_static_source_cache_requires_fresh_timezone_aware_timestamp():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    assert server._cached_source_is_fresh(
        {"status": "AVAILABLE", "retrieved_at": (now - timedelta(minutes=60)).isoformat()},
        120,
        now,
    )
    assert not server._cached_source_is_fresh(
        {"status": "AVAILABLE", "retrieved_at": (now - timedelta(minutes=121)).isoformat()},
        120,
        now,
    )
    assert not server._cached_source_is_fresh(
        {"status": "AVAILABLE", "retrieved_at": "2026-12-20T11:00:00"},
        120,
        now,
    )
    assert server._cached_source_is_fresh(
        {"status": "PARTIAL", "retrieved_at": (now - timedelta(hours=5)).isoformat()},
        1440,
        now,
        partial_max_age_minutes=360,
    )
    assert not server._cached_source_is_fresh(
        {"status": "PARTIAL", "retrieved_at": (now - timedelta(hours=7)).isoformat()},
        1440,
        now,
        partial_max_age_minutes=360,
    )


def test_fetch_metno_rejects_forecast_with_less_than_seven_future_days(monkeypatch):
    async def fake_get_json(_client, _url, *, params=None, if_modified_since=None):
        return metno_payload(120), server.now_utc(), {}, False
    monkeypatch.setattr(server, "get_json", fake_get_json)
    with pytest.raises(ValueError, match="minimum is 168"):
        asyncio.run(server.fetch_metno(object(), "Formigal"))


def test_fetch_metno_accepts_at_least_seven_future_days(monkeypatch):
    async def fake_get_json(_client, _url, *, params=None, if_modified_since=None):
        payload = metno_payload(220)
        payload["geometry"]["coordinates"] = [params["lon"], params["lat"], 1850]
        return payload, server.now_utc(), {}, False
    monkeypatch.setattr(server, "get_json", fake_get_json)
    result = asyncio.run(server.fetch_metno(object(), "Panticosa"))
    assert result["horizon_days"] >= 7

def test_fetch_metno_requests_four_decimal_coordinates_and_uses_provider_grid_altitude(monkeypatch):
    captured = {}

    async def fake_get_json(_client, _url, *, params=None, if_modified_since=None):
        captured.update(params or {})
        payload = metno_payload(220)
        payload["geometry"]["coordinates"] = [params["lon"], params["lat"], 1850]
        return payload, server.now_utc(), {}, False

    monkeypatch.setattr(server, "get_json", fake_get_json)
    result = asyncio.run(server.fetch_metno(object(), "Panticosa"))

    assert captured == {"lat": 42.7044, "lon": -0.2753}
    assert result["model_updated_at"]
    assert result["freshness"] == "LIVE"
    assert result["rows"][0]["pressure_at_altitude_estimated_hpa"] is not None
    assert result["rows"][0]["wet_bulb_c"] is not None
    assert result["requested_point"]["altitude_m"] == 1850
    assert result["requested_point"]["altitude_source"] == "MET Norway model grid elevation"
    assert result["requested_point"]["coordinate_source"] == "existing_repo_configuration_not_independently_verified"


def test_wet_bulb_requires_pressure_and_responds_to_altitude_pressure():
    at_lower_pressure = server.wet_bulb_c(-3.0, 80.0, 810.0)
    at_higher_pressure = server.wet_bulb_c(-3.0, 80.0, 1000.0)

    assert at_lower_pressure is not None
    assert at_higher_pressure is not None
    assert at_lower_pressure < at_higher_pressure
    assert server.wet_bulb_c(-3.0, 80.0, None) is None


def test_fetch_metno_rejects_stale_model_run(monkeypatch):
    payload = metno_payload(220)
    payload["properties"]["meta"]["updated_at"] = (
        datetime.now(timezone.utc) - timedelta(hours=13)
    ).isoformat()

    async def fake_get_json(_client, _url, *, params=None, if_modified_since=None):
        return payload, server.now_utc(), {}, False

    monkeypatch.setattr(server, "get_json", fake_get_json)
    with pytest.raises(ValueError, match="older than 8 hours"):
        asyncio.run(server.fetch_metno(object(), "Formigal"))


def test_get_json_stops_after_http_429_without_retry():
    class Response:
        status_code = 429
        headers = {}

    class Client:
        calls = 0
        async def get(self, *args, **kwargs):
            self.calls += 1
            return Response()

    client = Client()
    with pytest.raises(RuntimeError, match="HTTP_429_RATE_LIMITED"):
        asyncio.run(server.get_json(client, "https://api.met.no/test"))
    assert client.calls == 1


def test_fetch_metno_uses_if_modified_since_and_reuses_304_cache(monkeypatch):
    captured = {}

    async def fake_get_json(_client, _url, *, params=None, if_modified_since=None):
        captured["if_modified_since"] = if_modified_since
        return None, server.now_utc(), {
            "expires": "Tue, 22 Dec 2026 18:00:00 GMT",
            "last-modified": "Tue, 22 Dec 2026 12:00:00 GMT",
        }, True

    cached = {
        "rows": [{"valid_at": "2026-12-22T12:00:00Z"}],
        "retrieved_at": server.now_utc(),
        "model_updated_at": server.now_utc(),
        "last_modified": "Tue, 22 Dec 2026 12:00:00 GMT",
        "source": "MET Norway",
        "requested_point": {
            "latitude": server.AREAS["Formigal"]["latitude"],
            "longitude": server.AREAS["Formigal"]["longitude"],
            "altitude_m": 1800,
            "altitude_source": "operator_supplied_forecast_point",
        },
    }
    monkeypatch.setattr(server, "get_json", fake_get_json)
    result = asyncio.run(server.fetch_metno(object(), "Formigal", cached_bundle=cached))

    assert captured["if_modified_since"] == cached["last_modified"]
    assert result["rows"] == cached["rows"]
    assert result["freshness"] == "LIVE"
    assert result["expires_at"] == "2026-12-22T18:00:00Z"


def test_metno_request_cooldown_enforces_six_hour_global_model_interval():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    assert server._metno_request_cooldown_active(
        {"retrieved_at": (now - timedelta(minutes=359)).isoformat()}, now
    )
    assert not server._metno_request_cooldown_active(
        {"retrieved_at": (now - timedelta(minutes=360)).isoformat()}, now
    )
    assert not server._metno_request_cooldown_active(
        {"retrieved_at": "2026-12-20T11:00:00"}, now
    )


def test_provider_refresh_interval_matches_six_hour_global_cadence():
    assert server.REFRESH_INTERVAL_SECONDS == 6 * 60 * 60


def test_planner_excludes_intervals_that_started_before_refresh_time():
    start = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)
    rows = [
        {"valid_at": (start + timedelta(hours=hour)).isoformat().replace("+00:00", "Z"), "wet_bulb_c": -4.0}
        for hour in range(3)
    ]

    result = server.make_planner(
        {"Formigal": {"rows": rows, "source": "MET Norway", "freshness": "LIVE"}},
        "2026-12-20T00:30:00Z",
    )

    area = result["areas"]["Formigal"]
    assert area["evaluated_hourly_intervals"] == 1
    assert area["favourable_forecast_hours_screening"] == 1


def test_metno_request_cooldown_honours_expires_header():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    bundle = {
        "retrieved_at": (now - timedelta(hours=1)).isoformat(),
        "expires_at": (now + timedelta(hours=8)).isoformat(),
    }
    assert server._metno_request_cooldown_active(bundle, now)
    assert server._metno_request_cooldown_active(bundle, now + timedelta(hours=6))
    assert not server._metno_request_cooldown_active(
        bundle, now + timedelta(hours=8)
    )


def test_metno_not_modified_response_preserves_stale_model_state(monkeypatch):
    now = datetime.now(timezone.utc)
    cached = {
        "rows": [{"valid_at": now.isoformat().replace("+00:00", "Z")}],
        "model_updated_at": (now - timedelta(hours=9)).isoformat().replace("+00:00", "Z"),
        "last_modified": "Mon, 21 Dec 2026 12:00:00 GMT",
        "source": "MET Norway Locationforecast 2.0",
        "requested_point": {
            "latitude": server.AREAS["Formigal"]["latitude"],
            "longitude": server.AREAS["Formigal"]["longitude"],
            "altitude_m": 1800,
            "altitude_source": "operator_supplied_forecast_point",
        },
    }
    async def not_modified(*args, **kwargs):
        return None, now.isoformat().replace("+00:00", "Z"), {"expires": "Tue, 22 Dec 2026 12:00:00 GMT"}, True
    monkeypatch.setattr(server, "get_json", not_modified)
    result = asyncio.run(server.fetch_metno(object(), "Formigal", cached_bundle=cached))
    assert result["freshness"] == "STALE"
    assert result["model_updated_at"] == cached["model_updated_at"]


def test_get_json_does_not_retry_nonrecoverable_client_errors():
    class Response:
        status_code = 403
        headers = {}

    class Client:
        calls = 0
        async def get(self, *args, **kwargs):
            self.calls += 1
            return Response()

    client = Client()
    with pytest.raises(RuntimeError, match="HTTP_403"):
        asyncio.run(server.get_json(client, "https://api.met.no/test"))
    assert client.calls == 1


def test_forecast_contract_status_is_stale_if_any_resort_snapshot_is_stale():
    status, reason = server.aggregate_forecast_status({
        "Formigal": {"freshness": "LIVE"},
        "Panticosa": {"freshness": "STALE"},
    })
    assert status == "STALE"
    assert "stale" in reason.lower()


def test_forecast_contract_status_is_partial_if_any_resort_state_is_invalid():
    status, reason = server.aggregate_forecast_status({
        "Formigal": {"freshness": "LIVE"},
        "Panticosa": {"freshness": "ERROR"},
    })
    assert status == "PARTIAL"
    assert reason


def test_fetch_metno_requires_human_terms_acceptance(monkeypatch):
    monkeypatch.delenv("METNO_TERMS_ACCEPTED", raising=False)

    async def should_not_call_provider(*args, **kwargs):
        raise AssertionError("provider must not be called before human acceptance")

    monkeypatch.setattr(server, "get_json", should_not_call_provider)
    with pytest.raises(RuntimeError, match="METNO_TERMS_ACCEPTANCE_REQUIRED"):
        asyncio.run(server.fetch_metno(object(), "Formigal"))


def test_refresh_all_does_not_reuse_cached_provider_data_before_human_acceptance(monkeypatch):
    monkeypatch.delenv("METNO_TERMS_ACCEPTED", raising=False)
    with pytest.raises(RuntimeError, match="METNO_TERMS_ACCEPTANCE_REQUIRED"):
        asyncio.run(server.refresh_all())


def test_source_status_preserves_licence_attribution_and_terms_provenance():
    stamp = server.now_utc()
    result = server.classify_source_status({
        "id": "met_norway_formigal",
        "name": "MET Norway Formigal",
        "state": "LIVE",
        "retrieved_at": stamp,
        "source_updated_at": stamp,
        "freshness_minutes": server.MAX_MODEL_AGE_MINUTES,
        "source_url": server.METNO_URL,
        "license": "CC BY 4.0",
        "license_status": "CC_BY_4_0; MET_NO_TERMS_ACCEPTANCE_REQUIRED",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "MET Norway; meteorological fields processed by NIEVE",
        "terms_url": "https://docs.api.met.no/doc/TermsOfService",
        "terms_acceptance_required": True,
        "terms_accepted": True,
    })

    assert result["license"] == "CC BY 4.0"
    assert result["license_status"].startswith("CC_BY_4_0")
    assert result["license_url"].endswith("/by/4.0/")
    assert result["attribution"].endswith("processed by NIEVE")
    assert result["terms_acceptance_required"] is True
    assert result["terms_accepted"] is True


def test_forecast_cache_is_invalidated_when_requested_point_changes():
    cached = {
        "requested_point": {
            "latitude": 42.7625,
            "longitude": -0.3928,
            "altitude_m": 1800,
            "altitude_source": "operator_supplied_forecast_point",
        }
    }
    assert server._forecast_cache_matches_request(cached, "Formigal") is False

    cached["requested_point"] = {
        "latitude": 42.7771,
        "longitude": -0.3593,
        "altitude_m": 1800,
        "altitude_source": "operator_supplied_forecast_point",
    }
    assert server._forecast_cache_matches_request(cached, "Formigal") is True


def test_panticosa_cache_requires_provider_grid_altitude():
    cached = {
        "requested_point": {
            "latitude": 42.7044,
            "longitude": -0.2753,
            "altitude_m": 1850,
            "altitude_source": "MET Norway model grid elevation",
        }
    }
    assert server._forecast_cache_matches_request(cached, "Panticosa") is True
    cached["requested_point"]["altitude_source"] = "unverified_hardcoded_altitude"
    assert server._forecast_cache_matches_request(cached, "Panticosa") is False



def test_formigal_forecast_uses_configured_operator_point_and_altitude(monkeypatch):
    captured = {}

    async def fake_get_json(_client, _url, *, params=None, if_modified_since=None):
        captured.update(params or {})
        payload = metno_payload(220)
        payload["geometry"]["coordinates"] = [params["lon"], params["lat"], 1720]
        return payload, server.now_utc(), {}, False

    monkeypatch.setattr(server, "get_json", fake_get_json)
    result = asyncio.run(server.fetch_metno(object(), "Formigal"))

    assert captured == {"lat": 42.7771, "lon": -0.3593, "altitude": 1800}
    assert result["requested_point"]["latitude"] == 42.7771
    assert result["requested_point"]["longitude"] == -0.3593
    assert result["requested_point"]["altitude_m"] == 1800
    assert result["requested_point"]["altitude_source"] == "operator_supplied_forecast_point"
    assert result["requested_point"]["coordinate_source"] == "user_supplied"
    assert result["model_grid_point"]["altitude_m"] == 1720


def test_met_norway_forecast_is_stale_at_exact_eight_hour_boundary():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {
        "id": "MET_NORWAY",
        "name": "MET Norway",
        "state": "LIVE",
        "retrieved_at": (now - timedelta(hours=8)).isoformat(),
        "freshness_minutes": server.MAX_MODEL_AGE_MINUTES,
    }
    assert server.classify_source_status(record, now)["status"] == "stale"


def test_met_norway_forecast_is_stale_after_eight_hours():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {
        "id": "MET_NORWAY",
        "name": "MET Norway",
        "state": "LIVE",
        "retrieved_at": (now - timedelta(hours=9)).isoformat(),
        "freshness_minutes": server.MAX_MODEL_AGE_MINUTES,
    }
    assert server.classify_source_status(record, now)["status"] == "stale"


def test_met_norway_forecast_remains_available_within_eight_hour_grace():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {
        "id": "MET_NORWAY",
        "name": "MET Norway",
        "state": "LIVE",
        "retrieved_at": (now - timedelta(hours=7)).isoformat(),
        "freshness_minutes": server.MAX_MODEL_AGE_MINUTES,
    }
    assert server.classify_source_status(record, now)["status"] == "available"


def test_free_mvp_refresh_workflow_restores_deploy_root_snapshot_paths():
    workflow = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "nieve-free-mvp-refresh.yml"
    content = workflow.read_text(encoding="utf-8")
    assert "git archive origin/deploy data/snapshots data/current | tar -x -C /tmp/nieve-deploy-data" in content
    assert "site/data/snapshots" not in content
    assert "site/data/current" not in content


def test_free_mvp_refresh_workflow_requires_human_metno_terms_acceptance():
    workflow = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "nieve-free-mvp-refresh.yml"
    content = workflow.read_text(encoding="utf-8")
    assert 'METNO_TERMS_ACCEPTED: ${{ vars.METNO_TERMS_ACCEPTED }}' in content
    assert 'if [ "${METNO_TERMS_ACCEPTED:-}" != "true" ]; then' in content
    assert "exit 1" in content


def test_cached_model_freshness_uses_provider_timestamp_and_eight_hour_limit():
    now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
    assert server.cached_model_freshness({
        "model_updated_at": (now - timedelta(hours=7, minutes=59)).isoformat()
    }, now) == "LIVE"
    assert server.cached_model_freshness({
        "model_updated_at": (now - timedelta(hours=8)).isoformat()
    }, now) == "STALE"
    assert server.cached_model_freshness({
        "model_updated_at": (now + timedelta(minutes=1)).isoformat()
    }, now) == "ERROR"
    assert server.cached_model_freshness({}, now) == "ERROR"


def test_met_norway_exact_eight_hour_boundary_is_stale():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    record = {
        "id": "MET_NORWAY",
        "name": "MET Norway",
        "state": "LIVE",
        "retrieved_at": (now - timedelta(minutes=server.MAX_MODEL_AGE_MINUTES)).isoformat(),
        "freshness_minutes": server.MAX_MODEL_AGE_MINUTES,
    }
    assert server.classify_source_status(record, now)["status"] == "stale"


def test_static_publication_readiness_guard_fails_closed():
    with pytest.raises(RuntimeError, match="FREE_MVP_NOT_READY"):
        server.require_publication_ready({"data_ready": False})
    with pytest.raises(RuntimeError, match="FREE_MVP_NOT_READY"):
        server.require_publication_ready({})
    ready = {"data_ready": True, "publication_status": "AVAILABLE", "contract_count": 8}
    partial = {"data_ready": True, "publication_status": "PARTIAL", "ready_areas": ["Formigal"]}
    assert server.require_publication_ready(ready) is ready
    assert server.require_publication_ready(partial) is partial


def test_static_builder_rejects_mixed_contract_generations():
    builder_path = Path(__file__).resolve().parents[2] / "scripts" / "build_free_mvp_site.py"
    spec = importlib.util.spec_from_file_location("nieve_static_builder", builder_path)
    assert spec and spec.loader
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    payloads = {
        name: {"schema_version": "1.0", "generated_at": "2026-12-22T00:00:00Z", "status": "AVAILABLE"}
        for name in builder.CONTRACTS
    }
    assert builder.validate_contract_payloads(payloads) is payloads
    payloads["alerts"] = {**payloads["alerts"], "generated_at": "2026-12-22T06:00:00Z"}
    with pytest.raises(ValueError, match="atomic refresh generation"):
        builder.validate_contract_payloads(payloads)


def test_atomic_contract_publication_recovers_backup_when_current_directory_is_missing(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    current = data_root / "current"
    backup = data_root / ".previous"
    backup.mkdir(parents=True)
    (backup / "forecast.json").write_text('{"schema_version":"1.0"}', encoding="utf-8")
    monkeypatch.setattr(server, "DATA_ROOT", data_root)
    monkeypatch.setattr(server, "CURRENT_DIR", current)

    server.recover_atomic_publication()

    assert (current / "forecast.json").is_file()
    assert not backup.exists()


def test_atomic_contract_publication_keeps_current_and_discards_stale_backup(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    current = data_root / "current"
    backup = data_root / ".previous"
    current.mkdir(parents=True)
    backup.mkdir(parents=True)
    (current / "version.txt").write_text("new", encoding="utf-8")
    (backup / "version.txt").write_text("old", encoding="utf-8")
    monkeypatch.setattr(server, "DATA_ROOT", data_root)
    monkeypatch.setattr(server, "CURRENT_DIR", current)

    server.recover_atomic_publication()

    assert (current / "version.txt").read_text(encoding="utf-8") == "new"
    assert not backup.exists()
