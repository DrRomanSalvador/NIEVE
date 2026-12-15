from app.miteco_erhin_reports import parse_miteco_erhin_ebro_pdf, _normalise


def test_miteco_erhin_pdf_text_field_parser_accepts_decimal_comma_and_basin_values():
    # Build a small synthetic text PDF fixture with pypdf's writer.
    from io import BytesIO
    from reportlab.pdfgen import canvas

    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.drawString(40, 780, "EVOLUCION DE LA RESERVA DE NIEVE")
    pdf.drawString(40, 760, "Fecha del informe: 25/05/2026")
    pdf.drawString(40, 700, "GALLEGO EN EMBALSE DE BUBAL")
    pdf.drawString(40, 680, "Fecha: 25/05/2026")
    pdf.drawString(40, 660, "Cota de inicio de nieve (m): 2174,00")
    pdf.drawString(40, 640, "Superficie total innivada (km2): 86,11")
    pdf.drawString(40, 620, "Altura equivalente de agua media (mm): 509,01")
    pdf.drawString(40, 600, "Volumen de agua en forma de nieve (hm3): 43,83")
    pdf.save()
    result = parse_miteco_erhin_ebro_pdf(stream.getvalue())
    assert result["status"] == "PARSED"
    basin = result["basin_summaries"][0]
    assert basin["basin"] == "Gallego En Embalse De Bubal"
    assert basin["report_date"] == "2026-05-25"
    assert basin["snowline_elevation_m"] == 2174.0
    assert basin["snow_covered_area_km2"] == 86.11
    assert basin["mean_water_equivalent_mm"] == 509.01
    assert basin["vafn_hm3"] == 43.83
    assert basin["measurement_scale"] == "BASIN"


def test_miteco_erhin_pdf_parser_preserves_missing_snowline_as_null():
    from io import BytesIO
    from reportlab.pdfgen import canvas

    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.drawString(40, 780, "Fecha del informe: 25/05/2026")
    pdf.drawString(40, 700, "GALLEGO EN EMBALSE DE BUBAL")
    pdf.drawString(40, 680, "Fecha: 25/05/2026")
    pdf.drawString(40, 660, "Cota de inicio de nieve (m): Dato no disponible")
    pdf.drawString(40, 640, "Superficie total innivada (km2): 0,00")
    pdf.drawString(40, 620, "Altura equivalente de agua media (mm): 0,00")
    pdf.drawString(40, 600, "Volumen de agua en forma de nieve (hm3): 0,00")
    pdf.save()
    result = parse_miteco_erhin_ebro_pdf(stream.getvalue())
    basin = result["basin_summaries"][0]
    assert basin["snowline_elevation_m"] is None
    assert basin["snow_covered_area_km2"] == 0.0


def test_miteco_erhin_pdf_parser_rejects_non_pdf_bytes():
    import pytest
    with pytest.raises(ValueError, match="invalid_or_oversized"):
        parse_miteco_erhin_ebro_pdf(b"not a pdf")
