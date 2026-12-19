from app.catalog import PISTES, PISTES_CATALOG_METADATA


def test_catalog_matches_official_formigal_panticosa_inventory_counts():
    assert len(PISTES) == 147
    assert PISTES_CATALOG_METADATA["catalog_by_resort"] == {
        "formigal": 101, "panticosa": 46
    }
    assert PISTES_CATALOG_METADATA["catalog_difficulty_totals"] == {
        "green": 11, "blue": 40, "red": 50, "black": 41, "itinerary": 5
    }
    assert PISTES_CATALOG_METADATA["inventory_count_match"] is True


def test_catalog_keeps_unverified_piste_elevations_explicit():
    assert all(piste.elevation_status == "unverified_sector_proxy" for piste in PISTES)
    assert all(piste.geometry_status == "not_available" for piste in PISTES)
