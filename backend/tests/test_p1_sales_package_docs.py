from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_commercial_material_covers_p1_public_sources():
    paths = [
        ROOT / "docs" / "SALES_DECK_8_SLIDES.md",
        ROOT / "docs" / "ONE_PAGER_STATION_PILOT.md",
        ROOT / "docs" / "GUIA_USUARIO_ES.md",
        ROOT / "docs" / "COMMERCIAL_MVP_0.6.1.md",
    ]
    content = "\n".join(path.read_text(encoding="utf-8") for path in paths)
    for source in ("AEMET", "SAIH Ebro", "ERHIN", "Aramón", "Copernicus CLMS", "ICEARAGON", "CNIG"):
        assert source in content
    assert "ASTER/VAFN" in content
    assert "MDT" in content
    assert "CATALOGUE_ONLY" in content
    assert "No hay espesor medido en cada pista" in content


def test_commercial_material_does_not_claim_public_data_is_fully_licensed_or_piste_calibrated():
    content = (ROOT / "docs" / "COMMERCIAL_MVP_0.6.1.md").read_text(encoding="utf-8")
    assert "Acceso público no implica derecho comercial" in content
    assert "no se declara precisión científica" in content
    assert "no se toman decisiones operativas" in content


def test_p1_guide_does_not_describe_gis_and_public_sources_as_absent():
    guide = (ROOT / "docs" / "GUIA_USUARIO_ES.md").read_text(encoding="utf-8")
    assert "GIS oficial" in guide
    assert "No incluye GIS oficial" not in guide
    assert "Panticosa no forma parte de este MVP" not in guide
