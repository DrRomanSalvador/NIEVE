from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app import main


def _sample_history():
    return {
        "status": "OK",
        "resort": "formigal",
        "items": [{
            "prediction_id": 7,
            "run_id": 3,
            "resort": "formigal",
            "piste_id": "for-001",
            "piste": "Pista de prueba",
            "sector": "Anayet",
            "valid_at": "2026-12-21T12:00:00+00:00",
            "horizon_hours": 24,
            "swe_mm": {"p10": 12.0, "p50": 18.0, "p90": 24.0},
            "continuity_probability": 0.8,
            "ros_risk_index": 0.1,
            "operational_status": "unknown",
            "run_created_at": "2026-12-21T00:00:00+00:00",
            "provider": "open_meteo_public",
            "model_version": "test",
            "mode": "public",
            "weather_snapshot": {
                "sha256": "a" * 64,
                "snapshot_id": "a" * 24,
                "fetched_at": "2026-12-21T00:00:00+00:00",
                "source": "open_meteo_public",
                "provenance_status": "valid",
            },
        }],
        "pagination": {"total": 1, "limit": 100, "offset": 0, "has_more": False},
    }


def test_history_endpoint_returns_persisted_records_and_snapshot_provenance(monkeypatch):
    calls = []

    async def fake_history(resort, **kwargs):
        calls.append((resort, kwargs))
        return _sample_history()

    monkeypatch.setattr(main, "load_prediction_history", fake_history)
    response = TestClient(main.app).get("/api/history?resort=formigal&from=2026-12-21&to=2026-12-21")
    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["weather_snapshot"]["sha256"] == "a" * 64
    assert body["items"][0]["provider"] == "open_meteo_public"
    assert calls[0][0] == "formigal"
    assert calls[0][1]["start_date"] == date(2026, 12, 21)
    assert calls[0][1]["end_date"] == date(2026, 12, 21)


def test_history_endpoint_rejects_inverted_date_range(monkeypatch):
    async def forbidden(*args, **kwargs):
        raise AssertionError("database must not be queried for an invalid range")

    monkeypatch.setattr(main, "load_prediction_history", forbidden)
    response = TestClient(main.app).get("/api/history?resort=formigal&from=2026-12-22&to=2026-12-21")
    assert response.status_code == 422
    assert response.json()["detail"] == "history_date_range_inverted"


def test_history_csv_export_is_utf8_and_contains_provenance(monkeypatch):
    async def fake_history(*args, **kwargs):
        return _sample_history()

    monkeypatch.setattr(main, "load_prediction_history", fake_history)
    response = TestClient(main.app).get("/api/history/export.csv?resort=formigal")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert b"weather_snapshot_sha256" in response.content
    assert b"a" * 64 in response.content


def test_history_pdf_export_is_valid_pdf(monkeypatch):
    async def fake_history(*args, **kwargs):
        return _sample_history()

    monkeypatch.setattr(main, "load_prediction_history", fake_history)
    response = TestClient(main.app).get("/api/history/export.pdf?resort=formigal")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_history_api_fails_closed_when_database_is_unavailable(monkeypatch):
    async def unavailable(*args, **kwargs):
        return {"status": "UNAVAILABLE", "reason": "database_url_not_configured", "items": []}

    monkeypatch.setattr(main, "load_prediction_history", unavailable)
    response = TestClient(main.app).get("/api/history?resort=panticosa")
    assert response.status_code == 503
    assert response.json()["detail"] == "database_url_not_configured"


def test_frontend_exposes_history_and_exports_for_both_resorts():
    html_path = Path(__file__).resolve().parents[2] / "frontend" / "index.html"
    html = html_path.read_text(encoding="utf-8")
    for resort in ("formigal", "panticosa"):
        assert f"/api/history?resort={resort}" in html
        assert f'value="{resort}"' in html
    assert "/api/history/export.csv" in html
    assert "/api/history/export.pdf" in html
    assert 'name="from"' in html and 'name="to"' in html
