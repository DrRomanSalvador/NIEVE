from app.miteco_erhin_gis import parse_wms_capabilities


def test_miteco_erhin_wms_capabilities_extracts_named_layers_and_crs():
    xml = """<?xml version="1.0"?>
    <WMS_Capabilities xmlns="http://www.opengis.net/wms" version="1.3.0">
      <Capability><Layer><Title>ERHIN</Title><CRS>EPSG:25830</CRS>
        <Layer><Name>agua:Pertigas_Erhin</Name><Title>Red de pértigas</Title><CRS>EPSG:25830</CRS></Layer>
      </Layer></Capability>
    </WMS_Capabilities>"""
    result = parse_wms_capabilities(xml, service_id="snow_stakes",
                                    service_url="https://gis.miteco.gob.es/geoserver/agua/Pertigas_Erhin/wms")
    assert result["status"] == "AVAILABLE"
    assert result["layers"][0]["name"] == "agua:Pertigas_Erhin"
    assert "EPSG:25830" in result["layers"][0]["crs"]


def test_miteco_erhin_wms_capabilities_rejects_invalid_xml():
    import pytest
    with pytest.raises(ValueError, match="invalid_xml"):
        parse_wms_capabilities("<bad", service_id="snow_stakes", service_url="https://example.test/wms")


def test_miteco_erhin_wms_capabilities_reports_empty_layer_catalogue():
    xml = '<WMS_Capabilities><Capability><Layer><Title>root only</Title></Layer></Capability></WMS_Capabilities>'
    result = parse_wms_capabilities(xml, service_id="snow_stakes", service_url="https://example.test/wms")
    assert result["status"] == "NO_LAYERS_DISCOVERED"
    assert result["layers"] == []


def test_miteco_erhin_layers_api_exposes_official_wms_services(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_layers():
        return {"status":"AVAILABLE","source_id":"MITECO_ERHIN_GIS",
                "services":[{"service_id":"snow_stakes","status":"AVAILABLE",
                             "url":"https://gis.miteco.gob.es/geoserver/agua/Pertigas_Erhin/wms",
                             "layers":[{"name":"agua:Pertigas_Erhin","title":"Red de pértigas","crs":["EPSG:25830"]}]}]}

    monkeypatch.setattr(main,"fetch_miteco_erhin_wms_layers",fake_layers)
    response=TestClient(main.app).get("/api/v1/geospatial/erhin/layers")
    assert response.status_code==200
    assert response.json()["source_id"]=="MITECO_ERHIN_GIS"


def test_miteco_erhin_official_download_catalogue_exposes_eight_valid_shp_and_gml_links():
    from app.miteco_erhin_gis import OFFICIAL_DOWNLOADS

    assert len(OFFICIAL_DOWNLOADS) == 8
    assert {item["format"] for item in OFFICIAL_DOWNLOADS} == {"SHP", "GML INSPIRE"}
    assert {item["dataset"] for item in OFFICIAL_DOWNLOADS} == {
        "ERHIN snow stakes", "ERHIN telenivometers",
        "ERHIN snow sub-basins", "ERHIN Spanish Pyrenees glaciers",
    }
    assert all(item["url"].startswith("https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=")
               for item in OFFICIAL_DOWNLOADS)


def test_miteco_erhin_wms_catalogue_includes_glacier_service():
    from app.miteco_erhin_gis import SERVICES

    assert set(SERVICES) == {"snow_stakes", "telenivometers", "snow_subbasins", "glaciers"}
    assert SERVICES["glaciers"]["fallback_url"].startswith("https://wms.mapama.gob.es/")
