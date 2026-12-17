from app.icearagon_services import (
    parse_icearagon_wcs_capabilities,
    parse_icearagon_wms_capabilities,
    parse_icearagon_atom_feed,
)


def test_icearagon_wcs_capabilities_exposes_official_mdt5_and_derived_terrain_layers():
    xml = b"""<?xml version="1.0"?>
    <WCS_Capabilities xmlns="http://www.opengis.net/wcs">
      <ContentMetadata>
        <CoverageOfferingBrief><name>MDT_5m</name><label>Modelo Digital del Terreno 5 m</label></CoverageOfferingBrief>
        <CoverageOfferingBrief><name>MDT_20m</name><label>Modelo Digital del Terreno 20 m</label></CoverageOfferingBrief>
        <CoverageOfferingBrief><name>Orientacion_20m</name><label>Orientaciones 20 m</label></CoverageOfferingBrief>
        <CoverageOfferingBrief><name>Pendiente_20m</name><label>Pendientes 20 m</label></CoverageOfferingBrief>
      </ContentMetadata>
    </WCS_Capabilities>"""
    result = parse_icearagon_wcs_capabilities(xml)
    assert [item["name"] for item in result] == ["MDT_5m", "MDT_20m", "Orientacion_20m", "Pendiente_20m"]
    assert result[0]["label"] == "Modelo Digital del Terreno 5 m"


def test_icearagon_wms_capabilities_extracts_orthophoto_layers():
    xml = """<?xml version="1.0"?>
    <WMS_Capabilities xmlns="http://www.opengis.net/wms">
      <Capability><Layer><Title>Root</Title>
        <Layer><Name>ortofoto_2025</Name><Title>Ortofoto reciente</Title></Layer>
        <Layer><Name>ortofoto_2018</Name><Title>Ortofoto historica</Title></Layer>
      </Layer></Capability>
    </WMS_Capabilities>""".encode("utf-8")
    result = parse_icearagon_wms_capabilities(xml)
    assert {item["name"] for item in result} == {"ortofoto_2025", "ortofoto_2018"}


def test_icearagon_atom_feed_keeps_only_exact_official_download_host():
    xml = b"""<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry><id>mdt5</id><title>MDT 5 m Formigal</title><updated>2025-01-01T00:00:00Z</updated>
        <link href="https://icearagon.aragon.es/downloads/mdt5.zip"/></entry>
      <entry><id>evil</id><title>External file</title>
        <link href="https://icearagon.aragon.es.evil.example/downloads/file.zip"/></entry>
    </feed>"""
    result = parse_icearagon_atom_feed(xml)
    assert len(result) == 2
    assert result[0]["link"] == "https://icearagon.aragon.es/downloads/mdt5.zip"
    assert result[1]["link"] is None


def test_icearagon_official_services_endpoint_returns_provenance(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_services():
        return {
            "status": "AVAILABLE",
            "source_id": "ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES",
            "services": {"wcs_terrain": {"status": "AVAILABLE", "count": 4}},
            "download_status": "CATALOGUE_ONLY",
        }

    monkeypatch.setattr(main, "fetch_icearagon_official_services", fake_services)
    response = TestClient(main.app).get("/api/v1/geospatial/icearagon/services")
    assert response.status_code == 200
    assert response.json()["source_id"] == "ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES"
    assert response.json()["download_status"] == "CATALOGUE_ONLY"
