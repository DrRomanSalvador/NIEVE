from app.miteco_erhin_national_vafn import get_miteco_erhin_national_vafn_snapshots


def test_pae_2012_national_vafn_values_are_exact_and_preserve_national_support():
    result = get_miteco_erhin_national_vafn_snapshots()
    assert result["spatial_support"] == "NATIONAL_TOTAL_FOUR_MOUNTAIN_SYSTEMS"
    assert result["provenance"] == "EXACT_VALUES_TRANSCRIBED_FROM_OFFICIAL_TABLE"
    assert [(row["report_date"], row["vafn_hm3"]) for row in result["snapshots"]] == [
        ("2011-06-30", 0.3),
        ("2012-06-02", 32.8),
        ("2013-04-07", 2654.3),
    ]
    assert result["snapshots"][0]["modelled_surface_km2"] == 48386.9
    assert result["snapshots"][2]["contributions_hm3"] == 21281.2
    assert "not a Pyrenees-only" in result["notice"]


def test_pae_2012_national_vafn_api_exposes_source_and_scope():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/api/v1/observations/erhin/national-vafn")
    assert response.status_code == 200
    assert response.json()["source_id"] == "MITECO_ERHIN_NATIONAL_VAFN_SNAPSHOTS_2011_2013"
    assert response.json()["spatial_support"] == "NATIONAL_TOTAL_FOUR_MOUNTAIN_SYSTEMS"
