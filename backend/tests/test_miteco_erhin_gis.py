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
