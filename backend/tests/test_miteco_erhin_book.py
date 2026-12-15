from app.miteco_erhin_book import (
    parse_erhin_2007_campaign_table,
    parse_erhin_basin_catalogue,
)


CATALOGUE = """
1 Aragón E029 E. de Yesa 2.166,4 1.086
2 Gállego E035 E. de Búbal 295,1 1.940
3 Ara A040G Boltaña 615,3 1.470
4 Cinca A051G E. Escalona 793,6 1.672
5 Ésera A258B Campo 541,7 1.809
6 N. Ribagorzana A137S Pont de Suert 566,6 1.849
7 Garona A019 Bossòst 475,7 1.893
8 Pallaresa E058M E. Talárn 2.046,3 1.627
9 Valira A022O Seo D'Urgel 549,0 1.912
10 Segre A023O Seo D'Urgel 1.239,6 1.683
"""

CAMPAIGN = """
PROGRAMA ERHIN
Fecha: 23/04/2007
1 Nela-E. del Ebro 681.5 ND ND ND ND
2 Irati-Salazar 620.9 0.0 0.0 0.5 0.0
3 Aragón en E. de Yesa 2,166.4 150.7 7.0 0.5 56.2
4 Gállego en E. de Búbal 295.1 129.8 44.0 0.4 79.3
5 Gállego en Sabiñánigo 306.5 23.9 7.8 0.4 12.1
6 Ara en Boltaña 615.3 86.6 14.1 0.5 60.3
7 Cinca en Escalona 793.6 158.2 19.9 0.5 66.5
8 Ésera en Campo 541.7 146.5 27.0 0.5 78.7
9 Ésera en Graus 325.0 2.4 0.7 0.5 0.6
10 Garona en Bossòst 475.7 236.0 49.6 0.4 88.2
11 Ribag. en Pont de Suert 566.6 147.0 25.9 0.4 48.8
12 Pallaresa en E. Talarn 2,064.3 293.2 14.2 0.4 72.4
13 Valira en Seo D'Urgel 549.0 152.0 27.7 0.5 32.1
14 Segre en Seo D'Urgel 1,239.6 158.0 12.7 0.5 38.7
Resto Cuenca Ebro 75,734.4 51.4 0.1 ND ND
ND. = DATO NO DISPONIBLE
"""


def test_erhin_book_basin_catalogue_preserves_area_and_mean_elevation():
    rows = parse_erhin_basin_catalogue(CATALOGUE)
    assert len(rows) == 10
    gallego = next(row for row in rows if "Gállego" in row["river_or_basin"])
    assert gallego["basin_area_km2"] == 295.1
    assert gallego["mean_elevation_m"] == 1940.0
    assert gallego["closure_station_code"] == "E035"


def test_erhin_2007_aster_campaign_extracts_gallego_and_aragon_outputs():
    rows = parse_erhin_2007_campaign_table(CAMPAIGN)
    assert len(rows) == 15
    gallego = next(row for row in rows if row["basin"] == "4 Gállego en E. de Búbal" or "Gállego en E. de Búbal" in row["basin"])
    assert gallego["report_date"] == "2007-04-23"
    assert gallego["snow_covered_area_km2"] == 129.8
    assert gallego["snow_covered_percent"] == 44.0
    assert gallego["vafn_hm3"] == 79.3
    assert gallego["measurement_scale"] == "BASIN"


def test_erhin_book_preserves_nd_as_null_and_real_zero_as_zero():
    rows = parse_erhin_2007_campaign_table(CAMPAIGN)
    nela = next(row for row in rows if "Nela" in row["basin"])
    irati = next(row for row in rows if "Irati" in row["basin"])
    assert nela["snow_covered_area_km2"] is None
    assert nela["vafn_hm3"] is None
    assert irati["snow_covered_area_km2"] == 0.0
    assert irati["vafn_hm3"] == 0.0


def test_erhin_2007_campaign_requires_source_date():
    assert parse_erhin_2007_campaign_table("1 Gállego 295.1 129.8 44.0 0.4 79.3") == []


def test_miteco_erhin_book_api_returns_2007_basin_historical_table(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_book():
        return {
            "status": "PARSED",
            "source_id": "MITECO_ERHIN_BOOK_1984_2008",
            "report_date": "2007-04-23",
            "historical_campaigns": [{"report_date": "2007-04-23", "basin": "Gallego"}],
        }

    monkeypatch.setattr(main, "fetch_miteco_erhin_book_historicals", fake_book)
    response = TestClient(main.app).get("/api/v1/observations/erhin/book-1984-2008")
    assert response.status_code == 200
    assert response.json()["source_id"] == "MITECO_ERHIN_BOOK_1984_2008"
    assert response.json()["historical_campaigns"][0]["report_date"] == "2007-04-23"
