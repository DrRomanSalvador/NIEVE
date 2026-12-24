import asyncio
from datetime import datetime, timedelta, timezone

from app import continuous_ingestion, weather


def test_ingest_weather_removes_binary_payload_before_jsonb_store(monkeypatch):
    captured = []

    async def fake_forecast_bundle(lat, lon, mode):
        return {
            "data": [{"time": "2026-12-17T00:00:00+00:00"}],
            "raw_payload_bytes": b'{"provider":"open_meteo"}',
            "metadata": {
                "source": "open_meteo_public",
                "synthetic": False,
                "snapshot_id": "a" * 24,
            },
        }

    def fake_put(source, payload, **kwargs):
        captured.append((source, payload, kwargs))
        return {"source": source, "backend": "postgresql"}

    monkeypatch.setattr(weather, "forecast_bundle", fake_forecast_bundle)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", fake_put)

    result = asyncio.run(continuous_ingestion.ingest_weather("formigal"))

    assert result["status"] == "ONLINE"
    full = next(payload for source, payload, _ in captured if source == "weather_formigal_full")
    assert "raw_payload_bytes" not in full
    assert full["metadata"]["source"] == "open_meteo_public"


def test_ingest_weather_disables_free_api_in_commercial_pilot(monkeypatch):
    captured = []

    def fake_put(source, payload, **kwargs):
        captured.append((source, payload, kwargs))
        return {"source": source, "backend": "postgresql"}

    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", fake_put)

    result = asyncio.run(continuous_ingestion.ingest_weather("formigal"))

    assert result == {"status": "DISABLED", "reason": "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_BUILD"}
    assert captured[0][0] == "weather_formigal"
    assert captured[0][1] is None
    assert captured[0][2]["status"] == "DISABLED"
    assert captured[0][2]["extra"]["free_api_disabled"] is True
    assert captured[0][2]["extra"]["paid_api_disabled"] is True
    assert captured[0][2]["extra"]["reason"] == "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_BUILD"


def test_ingest_ecmwf_projects_fresh_database_state_without_second_provider_fetch(monkeypatch):
    from app import db

    captured = []
    calls = []

    async def fake_status():
        calls.append("database_status")
        return {
            "status": "ready",
            "runs_count": 3,
            "values_count": 120,
            "latest_run_issued_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
            "latest_valid_at": datetime.now(timezone.utc).isoformat(),
        }

    def fake_put(source, payload, **kwargs):
        captured.append((source, payload, kwargs))
        return {"source": source, "backend": "postgresql"}

    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setattr(db, "nwp_persistence_status", fake_status)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", fake_put)

    result = asyncio.run(continuous_ingestion.ingest_ecmwf())

    assert result["status"] == "ONLINE"
    assert result["persisted"] is True
    assert result["runs"] == 3
    assert result["values"] == 120
    assert result["age_seconds"] <= 3600
    assert calls == ["database_status"]
    source, payload, kwargs = captured[0]
    assert source == "ecmwf_open_data"
    assert payload["duplicate_provider_fetch"] is False
    assert kwargs["extra"]["provider_requests_from_continuous_cycle"] is False


def test_ingest_ecmwf_reports_missing_database_values_as_unavailable(monkeypatch):
    from app import db

    captured = []

    async def fake_status():
        return {
            "status": "schema_ready_no_data",
            "runs_count": 0,
            "values_count": 0,
            "latest_run_issued_at": None,
            "latest_valid_at": None,
        }

    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setattr(db, "nwp_persistence_status", fake_status)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "put",
        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)),
    )

    result = asyncio.run(continuous_ingestion.ingest_ecmwf())

    assert result == {
        "status": "UNAVAILABLE",
        "persisted": False,
        "runs": 0,
        "values": 0,
        "latest_run_issued_at": None,
        "age_seconds": None,
    }
    assert captured[0][2]["status"] == "UNAVAILABLE"



def test_ingest_ecmwf_rejects_a_run_timestamp_far_in_the_future(monkeypatch):
    from app import db

    captured = []

    async def fake_status():
        return {
            "status": "ready",
            "runs_count": 1,
            "values_count": 12,
            "latest_run_issued_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            "latest_valid_at": None,
        }

    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setattr(db, "nwp_persistence_status", fake_status)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "put",
        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)),
    )

    result = asyncio.run(continuous_ingestion.ingest_ecmwf())

    assert result["status"] == "UNAVAILABLE"
    assert result["age_seconds"] is None
    assert captured[0][2]["status"] == "UNAVAILABLE"
    assert captured[0][1]["age_seconds"] is None


def test_metno_forecast_persists_provider_native_payload_with_identified_user_agent(monkeypatch):
    captured = []
    request = {}

    class FakeResponse:
        status_code = 200
        headers = {
            "Expires": "Wed, 24 Dec 2026 22:00:00 GMT",
            "Last-Modified": "Wed, 24 Dec 2026 12:00:00 GMT",
        }

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "properties": {
                    "meta": {"updated_at": "2026-12-24T12:00:00Z"},
                    "timeseries": [
                        {"time": "2026-12-24T12:00:00Z", "data": {"instant": {"details": {"air_temperature": -2.0}}}},
                        {"time": "2026-12-24T13:00:00Z", "data": {"instant": {"details": {"air_temperature": -2.5}}}},
                    ],
                }
            }

    class FakeClient:
        def __init__(self, **kwargs):
            request["headers"] = kwargs["headers"]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, *, params):
            request["url"] = url
            request["params"] = params
            return FakeResponse()

    monkeypatch.setattr(continuous_ingestion.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store,
        "put",
        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)),
    )

    result = asyncio.run(continuous_ingestion.ingest_metno_forecast("panticosa"))

    assert result["status"] == "ONLINE"
    assert result["timesteps"] == 2
    assert request["headers"]["User-Agent"].startswith("NIEVE/")
    assert request["params"] == {"lat": "42.7044", "lon": "-0.2753"}
    source, payload, kwargs = captured[0]
    assert source == "metno_locationforecast_panticosa"
    assert len(payload["properties"]["timeseries"]) == 2
    assert kwargs["status"] == "ONLINE"
    assert kwargs["extra"]["temporal_resolution"] == "provider_native_hourly_then_6h"
    assert kwargs["extra"]["license"] == "CC BY 4.0"
    assert len(kwargs["extra"]["payload_sha256"]) == 64
    assert kwargs["extra"]["last_modified"] == "Wed, 24 Dec 2026 12:00:00 GMT"


def test_metno_forecast_respects_expires_without_repeating_request(monkeypatch):
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    previous = {
        "extra": {"expires": future, "first_valid_at": "2026-12-24T12:00:00Z"},
        "payload": {"properties": {"timeseries": [{"time": "2026-12-24T12:00:00Z"}]}},
    }
    calls = []

    def forbidden_client(**kwargs):
        calls.append(kwargs)
        raise AssertionError("MET Norway request must not be repeated before Expires")

    monkeypatch.setattr(
        continuous_ingestion.continuous_store,
        "get",
        lambda *args, **kwargs: previous,
    )
    monkeypatch.setattr(continuous_ingestion.httpx, "AsyncClient", forbidden_client)

    result = asyncio.run(continuous_ingestion.ingest_metno_forecast("formigal"))

    assert result["status"] == "NO_NEW_SCENE"
    assert result["cached"] is True
    assert result["expires"] == future
    assert calls == []


def test_continuous_cycle_fetches_weather_for_both_resorts(monkeypatch):
    calls = []

    async def fake_weather(resort):
        calls.append(resort)
        return {"status": "ONLINE", "hours": 336}

    async def fake_source(*args, **kwargs):
        return {"status": "UNAVAILABLE"}

    monkeypatch.setattr(continuous_ingestion, "ingest_weather", fake_weather)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "snapshot", lambda: {})
    for name in (
        "ingest_aramon", "ingest_saih", "ingest_aemet_mountain",
        "ingest_aemet_station_observations", "ingest_aemet_mountain_forecast",
        "ingest_aemet_daily_history", "ingest_ecmwf", "ingest_aragon_avalanche_bulletin", "ingest_noaa_teleconnection_indices", "ingest_che_erhin",
        "ingest_icearagon",
    ):
        monkeypatch.setattr(continuous_ingestion, name, fake_source)

    result = asyncio.run(continuous_ingestion.run_continuous_cycle(include_satellite=False))

    assert calls == ["formigal", "panticosa"]
    assert result["online_or_degraded_count"] == 2
    assert [item["source"] for item in result["results"][:2]] == [
        "weather_formigal", "weather_panticosa",
    ]
    assert [item["source"] for item in result["results"]] == [
        "weather_formigal", "weather_panticosa", "aramon", "saih",
        "aemet_mountain", "aemet_station_observations",
        "aemet_mountain_forecast", "aemet_daily_history", "ecmwf",
        "aragon_avalanche", "noaa_teleconnections", "che_erhin", "icearagon",
    ]


def test_aragon_avalanche_bulletin_is_durably_ingested_with_regional_scope(monkeypatch):
    from app import aragon_avalanche

    captured = []
    payload = {
        "source": "ARAGON_AVALANCHE_BULLETIN",
        "source_url": "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml",
        "format": "CAAML_XML",
        "fetched_at": "2026-12-24T20:00:00+00:00",
        "payload_sha256": "a" * 64,
        "status": "AVAILABLE",
        "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
        "bulletins": [{"danger_ratings": [{"danger_level": "3"}], "avalanche_problems": []}],
        "limitations": ["regional forecast; not piste-specific"],
    }

    async def fake_fetch(*, force_refresh=False):
        assert force_refresh is True
        return payload

    monkeypatch.setattr(aragon_avalanche, "fetch_aragon_avalanche_bulletin", fake_fetch)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "put",
        lambda source, value, **kwargs: captured.append((source, value, kwargs)),
    )

    result = asyncio.run(continuous_ingestion.ingest_aragon_avalanche_bulletin())

    assert result["status"] == "ONLINE"
    assert result["bulletin_count"] == 1
    assert result["scope"] == "REGIONAL_ONLY"
    assert captured[0][0] == "aragon_avalanche_bulletin"
    assert captured[0][1] == payload
    assert captured[0][2]["status"] == "ONLINE"
    assert captured[0][2]["extra"]["payload_sha256"] == "a" * 64


def test_aragon_avalanche_bulletin_disabled_is_not_counted_as_live(monkeypatch):
    from app import aragon_avalanche

    captured = []
    async def fake_fetch(*, force_refresh=False):
        return {
            "status": "DISABLED",
            "source_url": "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml",
            "bulletins": [],
            "commercial_reuse_status": "NOT_AUTHORIZED",
        }

    monkeypatch.setattr(aragon_avalanche, "fetch_aragon_avalanche_bulletin", fake_fetch)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "put",
        lambda source, value, **kwargs: captured.append((source, value, kwargs)),
    )

    result = asyncio.run(continuous_ingestion.ingest_aragon_avalanche_bulletin())

    assert result["status"] == "DISABLED"
    assert captured[0][1] is None
    assert captured[0][2]["status"] == "DISABLED"


def test_noaa_teleconnection_ingestion_persists_daily_archive_with_scope(monkeypatch):
    from app import noaa_teleconnection_indices

    captured = []
    payload = {
        "status": "AVAILABLE",
        "age_days": 1,
        "latest_common_date": "2026-12-23",
        "scientific_scope": "TROPOSPHERIC_TELECONNECTION_COVARIATES",
        "indices": {
            "AO": {"count": 28000, "last_date": "2026-12-23", "values": []},
            "NAO": {"count": 28000, "last_date": "2026-12-23", "values": []},
            "PNA": {"count": 28000, "last_date": "2026-12-23", "values": []},
        },
        "limitations": ["not an SSW diagnostic"],
        "licence_status": "PUBLIC_DATA_TERMS_AND_COMMERCIAL_REUSE_REVIEW_REQUIRED",
    }

    async def fake_fetch():
        return payload

    monkeypatch.setattr(noaa_teleconnection_indices, "fetch_noaa_teleconnection_indices", fake_fetch)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "claim_request",
                        lambda *args, **kwargs: True)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "put",
        lambda source, value, **kwargs: captured.append((source, value, kwargs)),
    )

    result = asyncio.run(continuous_ingestion.ingest_noaa_teleconnection_indices())

    assert result["status"] == "ONLINE"
    assert result["indices"] == ["AO", "NAO", "PNA"]
    assert captured[0][0] == "noaa_cpc_daily_teleconnections"
    assert captured[0][1] is payload
    assert captured[0][2]["status"] == "ONLINE"
    assert captured[0][2]["extra"]["scientific_scope"] == "TROPOSPHERIC_TELECONNECTION_COVARIATES"


def test_noaa_daily_index_parser_handles_missing_values_and_rejects_bad_schema():
    from app.noaa_teleconnection_indices import parse_daily_index_csv

    csv_text = (
        "year,month,day,ao_index_cdas\n"
        "2026,12,22,-1.25\n"
        "2026,12,23,-999.0\n"
        "2026,12,24,0.75\n"
    )
    rows = parse_daily_index_csv(csv_text, "ao_index_cdas")
    assert rows == [
        {"date": "2026-12-22", "value": -1.25},
        {"date": "2026-12-24", "value": 0.75},
    ]

    import pytest
    with pytest.raises(ValueError, match="columns_missing"):
        parse_daily_index_csv("date,value\n2026-12-24,0.1\n", "ao_index_cdas")



def test_noaa_teleconnection_ingestion_skips_recent_success_for_24_hours(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from app import noaa_teleconnection_indices

    last_success = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "get",
        lambda *args, **kwargs: {"last_success_at": last_success},
    )
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "claim_request",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("recent success must skip lock")),
    )

    async def should_not_fetch():
        raise AssertionError("provider must not be called after a recent successful archive")

    monkeypatch.setattr(noaa_teleconnection_indices, "fetch_noaa_teleconnection_indices", should_not_fetch)
    result = asyncio.run(continuous_ingestion.ingest_noaa_teleconnection_indices())

    assert result["status"] == "SKIPPED_RECENT_SUCCESS"
    assert result["last_success_at"] == last_success
    assert 22 * 60 * 60 < result["next_request_interval_seconds"] <= 23 * 60 * 60


def test_noaa_teleconnection_ingestion_uses_15_minute_lock_without_recent_success(monkeypatch):
    from app import noaa_teleconnection_indices

    captured = []
    monkeypatch.setattr(continuous_ingestion.continuous_store, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "claim_request",
        lambda *args, **kwargs: captured.append((args, kwargs)) or True,
    )
    async def fake_fetch():
        return {
            "age_days": 1,
            "latest_common_date": "2026-12-23",
            "indices": {"AO": {}, "NAO": {}, "PNA": {}},
            "scientific_scope": "TROPOSPHERIC_TELECONNECTION_COVARIATES",
            "licence_status": "REVIEW_REQUIRED",
            "limitations": [],
        }

    monkeypatch.setattr(noaa_teleconnection_indices, "fetch_noaa_teleconnection_indices", fake_fetch)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", lambda *args, **kwargs: None)
    result = asyncio.run(continuous_ingestion.ingest_noaa_teleconnection_indices())

    assert result["status"] == "ONLINE"
    assert captured[0][1]["interval_seconds"] == 900


def test_noaa_teleconnection_ingestion_skips_when_request_lock_is_held(monkeypatch):
    from app import noaa_teleconnection_indices

    monkeypatch.setattr(continuous_ingestion.continuous_store, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        continuous_ingestion.continuous_store, "claim_request",
        lambda *args, **kwargs: False,
    )

    async def should_not_fetch():
        raise AssertionError("provider must not be called while another request owns the lock")

    monkeypatch.setattr(noaa_teleconnection_indices, "fetch_noaa_teleconnection_indices", should_not_fetch)
    result = asyncio.run(continuous_ingestion.ingest_noaa_teleconnection_indices())

    assert result["status"] == "SKIPPED_REQUEST_LOCK"
    assert result["retry_after_seconds"] == 900


def test_noaa_teleconnection_ingestion_does_not_fetch_without_persistence_cooldown(monkeypatch):
    from app import noaa_teleconnection_indices

    def unavailable(*args, **kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(continuous_ingestion.continuous_store, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "claim_request", unavailable)

    async def should_not_fetch():
        raise AssertionError("provider must not be called when durable cooldown state is unavailable")

    monkeypatch.setattr(noaa_teleconnection_indices, "fetch_noaa_teleconnection_indices", should_not_fetch)
    result = asyncio.run(continuous_ingestion.ingest_noaa_teleconnection_indices())

    assert result == {"status": "PERSISTENCE_UNAVAILABLE", "error": "RuntimeError"}
