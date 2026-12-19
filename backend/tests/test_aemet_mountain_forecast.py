from datetime import datetime, timezone

import pytest

from app.aemet_mountain_forecast import parse_aemet_mountain_forecast


def test_parse_daily_mountain_forecast_preserves_regional_scope_and_sections():
    html = """
    <html><body>
      <h2>Predicción montaña. Pirineo Aragonés</h2>
      <p>Validez: sábado, 19 diciembre 2026 de 0 a 24 horas (oficial)</p>
      <h3>Estado del cielo:</h3><p>Muy nuboso o cubierto.</p>
      <h3>Precipitaciones:</h3><p>Débiles a moderadas. Cota de nieve bajando a 1200 metros.</p>
      <h3>Tormentas:</h3><p>No se esperan.</p>
      <h3>Temperaturas:</h3><p>En ligero ascenso.</p>
      <h3>Viento:</h3><p>Fuerte del oeste en cotas altas.</p>
      <p>Seleccione una Zona Montañosa</p>
    </body></html>
    """
    fetched = datetime(2026, 12, 19, 10, tzinfo=timezone.utc)
    result = parse_aemet_mountain_forecast(html, page=3, fetched_at=fetched)

    assert result["status"] == "AVAILABLE"
    assert result["source_id"] == "AEMET_MOUNTAIN_DAILY_FORECAST"
    assert result["forecast_support"] == "REGIONAL_ARAGONESE_PYRENEES_DAILY"
    assert "cota de nieve bajando a 1200 metros" in result["sections"]["precipitaciones"]
    assert result["fetched_at"] == fetched.isoformat()
    assert any("not hourly" in item for item in result["limitations"])
    assert "probability" in " ".join(result["limitations"])


def test_missing_validity_does_not_create_forecast():
    html = "<html><body><p>Estado del cielo: nuboso</p></body></html>"
    result = parse_aemet_mountain_forecast(html, page=3)

    assert result["status"] == "UNPARSEABLE"
    assert result["validity"] is None
    assert result["summary"] is None


def test_forecast_page_range_is_strict():
    with pytest.raises(ValueError, match="page_out_of_range"):
        parse_aemet_mountain_forecast("<p>Validez: hoy</p>", page=2)
