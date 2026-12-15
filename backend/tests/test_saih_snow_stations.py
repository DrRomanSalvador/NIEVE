from app.saih_snow_stations import load_saih_snow_stations, saih_snow_station_summary


def test_saih_snow_station_inventory_has_formigal_and_panticosa_region_sites():
    payload = load_saih_snow_stations()
    summary = saih_snow_station_summary(payload)
    stations = {item["station_id"]: item for item in summary["stations"]}
    assert stations["N003"]["name"] == "Canal Roya"
    assert stations["N004"]["name"] == "Bachimaña"
    assert stations["N004"]["municipality"] == "Panticosa"
    assert stations["N004"]["z_m"] == 2220.0
    assert "datum and EPSG code not specified" in summary["coordinate_reference"]
    assert "No WGS84 conversion" in summary["notice"]
