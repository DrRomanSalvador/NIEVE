from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import data_trust
from app.data_trust import classify_source, evaluate

POLICY = {"weather_formigal": 3600, "aramon_snow_report": 7200}


def test_fresh_source_within_policy():
    result = classify_source("weather_formigal", {"class": "LIVE", "age_seconds": 120}, POLICY)
    assert result["verdict"] == "FRESCO"
    assert result["max_age_seconds"] == 3600


def test_stale_source_is_vencido():
    result = classify_source("weather_formigal", {"class": "LIVE", "age_seconds": 7200}, POLICY)
    assert result["verdict"] == "VENCIDO"


def test_missing_source_has_no_age_and_is_sin_datos():
    result = classify_source("saih_telenivometers", None, POLICY)
    assert result["verdict"] == "SIN_DATOS"
    assert result["age_seconds"] is None


def test_disabled_source_wins_over_age():
    result = classify_source("aramon_snow_report", {"class": "DISABLED", "age_seconds": 10}, POLICY)
    assert result["verdict"] == "DESACTIVADO"


def test_source_without_declared_policy_is_not_assumed_fresh():
    result = classify_source("fuente_nueva", {"class": "LIVE", "age_seconds": 1}, POLICY)
    assert result["verdict"] == "SIN_POLITICA"


def test_unknown_age_is_not_reported_as_fresh():
    result = classify_source("weather_formigal", {"class": "LIVE"}, POLICY)
    assert result["verdict"] == "SIN_EDAD"


def test_evaluate_reports_partial_availability_and_breaches():
    payload = evaluate(
        {
            "situation_at": "2026-12-19T10:00:00+00:00",
            "sources": {
                "weather_formigal": {"class": "LIVE", "age_seconds": 60},
                "aramon_snow_report": {"class": "DEGRADED", "age_seconds": 99999},
            },
        },
        POLICY,
    )
    assert payload["availability"] == "DISPONIBILIDAD_PARCIAL"
    assert payload["counts"]["FRESCO"] == 1
    assert payload["counts"]["VENCIDO"] == 1
    assert [b["source"] for b in payload["breaches"]] == ["aramon_snow_report"]
    assert "exactitud de la predicción" in payload["limits"]["does_not_evaluate"]


def test_evaluate_without_sources_does_not_claim_availability():
    payload = evaluate({"sources": {}}, POLICY)
    assert payload["availability"] == "SIN_FUENTES"
    assert payload["breaches"] == []


def test_endpoint_contract_uses_builder(monkeypatch):
    from app import mvp_production_routes

    def fake_build():
        return evaluate(
            {"situation_at": "2026-12-19T10:00:00+00:00",
             "sources": {"weather_formigal": {"class": "LIVE", "age_seconds": 30}}},
            POLICY,
        )

    monkeypatch.setattr(data_trust, "build_data_trust", fake_build)
    api = FastAPI()
    api.include_router(mvp_production_routes.router)
    client = TestClient(api)
    response = client.get("/api/ops/data-trust")
    assert response.status_code == 200
    body = response.json()
    assert body["availability"] == "DISPONIBILIDAD_COMPLETA"
    assert body["sources"]["weather_formigal"]["verdict"] == "FRESCO"
    assert response.headers["cache-control"] == "no-store"


def _csv_payload():
    return evaluate(
        {
            "situation_at": "2026-12-19T10:00:00+00:00",
            "sources": {
                "weather_formigal": {"class": "LIVE", "age_seconds": 60},
                "aramon_snow_report": {"class": "DEGRADED", "age_seconds": 99999},
                "fuente_sin_politica": {"class": "LIVE", "age_seconds": 5},
                "clms_fsc_catalogue": {"class": "MISSING"},
            },
        },
        POLICY,
    )


def test_csv_reports_verdicts_and_missing_as_ausente():
    from app.data_trust import to_csv

    lines = to_csv(_csv_payload()).strip().split("\n")
    assert lines[0].startswith("fuente,veredicto,motivo")
    body = "\n".join(lines[1:])
    assert "weather_formigal,FRESCO" in body
    assert "aramon_snow_report,VENCIDO" in body
    assert "fuente_sin_politica,SIN_POLITICA" in body
    assert "clms_fsc_catalogue,SIN_DATOS" in body
    assert "AUSENTE" in body


def test_csv_empty_payload_has_no_rows_and_no_availability_claim():
    from app.data_trust import to_csv

    lines = to_csv(evaluate({"sources": {}}, POLICY)).strip().split("\n")
    assert len(lines) == 1


def test_csv_endpoint_sets_attachment_and_no_store(monkeypatch):
    from app import mvp_production_routes

    monkeypatch.setattr(data_trust, "build_data_trust", _csv_payload)
    api = FastAPI()
    api.include_router(mvp_production_routes.router)
    client = TestClient(api)
    response = client.get("/api/ops/data-trust.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    assert "weather_formigal" in response.text
