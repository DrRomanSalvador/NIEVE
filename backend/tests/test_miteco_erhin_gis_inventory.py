import io
import zipfile

from fastapi.testclient import TestClient

from app import main
from app.miteco_erhin_gis import parse_erhin_gml_zip


def _zip_gml(xml: str) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("inventory.gml", xml)
    return output.getvalue()


def test_erhin_gml_parser_extracts_official_point_geometry_and_attributes():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"
      xmlns:erhin="https://example.miteco.gob.es/erhin" srsName="urn:ogc:def:crs:EPSG::25830">
      <gml:featureMember>
        <erhin:SnowStake gml:id="stake-001">
          <erhin:stationName>Canal Roya 1</erhin:stationName>
          <erhin:stationCode>CR-01</erhin:stationCode>
          <erhin:geometry><gml:Point srsName="urn:ogc:def:crs:EPSG::25830"><gml:pos>700000 4720000</gml:pos></gml:Point></erhin:geometry>
        </erhin:SnowStake>
      </gml:featureMember>
    </gml:FeatureCollection>
    """
    result = parse_erhin_gml_zip(
        _zip_gml(xml),
        source_url="https://gis.miteco.gob.es/descargas/gml-stakes.zip",
        dataset="ERHIN snow stakes",
    )
    assert result["feature_count"] == 1
    feature = result["features"][0]
    assert feature["feature_id"] == "stake-001"
    assert feature["geometry"]["coordinates_native"] == [[700000.0, 4720000.0]]
    assert feature["geometry"]["crs"] == "urn:ogc:def:crs:EPSG::25830"
    assert feature["properties"]["stationName"] == "Canal Roya 1"
    assert "geometry" not in feature["properties"]
    assert result["measurement_semantics"] == "OFFICIAL_ERHIN_GIS_INVENTORY_ONLY_NOT_SNOW_MEASUREMENTS"


def test_erhin_gml_parser_returns_polygon_bbox_without_claiming_point_measurements():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"
      xmlns:erhin="https://example.miteco.gob.es/erhin">
      <gml:featureMember>
        <erhin:SnowSubBasin gml:id="basin-01">
          <erhin:name>Gállego</erhin:name>
          <erhin:geometry><gml:Polygon srsName="EPSG:25830">
            <gml:exterior><gml:LinearRing><gml:posList>1 2 3 2 3 4 1 4 1 2</gml:posList></gml:LinearRing></gml:exterior>
          </gml:Polygon></erhin:geometry>
        </erhin:SnowSubBasin>
      </gml:featureMember>
    </gml:FeatureCollection>
    """
    result = parse_erhin_gml_zip(
        _zip_gml(xml),
        source_url="https://gis.miteco.gob.es/descargas/gml-basins.zip",
        dataset="ERHIN snow sub-basins",
    )
    feature = result["features"][0]
    assert feature["geometry"]["type"] == "Polygon"
    assert feature["geometry"]["bbox_native"] == [1.0, 2.0, 3.0, 4.0]
    assert feature["properties"]["name"] == "Gállego"


def test_erhin_gml_parser_rejects_invalid_zip():
    try:
        parse_erhin_gml_zip(b"not-a-zip", source_url="https://gis.miteco.gob.es/x.zip", dataset="test")
    except ValueError as exc:
        assert "invalid_zip" in str(exc)
    else:
        raise AssertionError("invalid GML archive must fail closed")


def test_erhin_gis_inventory_api_exposes_official_gml_features(monkeypatch):
    async def fake_inventory(force_refresh=False):
        return {
            "status": "AVAILABLE",
            "source_id": "MITECO_ERHIN_GIS",
            "datasets_discovered": 4,
            "datasets_parsed": 2,
            "datasets": [{"dataset": "ERHIN snow stakes", "feature_count": 113}],
            "notice": "Official inventory only; not snow measurements.",
        }

    monkeypatch.setattr(main, "fetch_miteco_erhin_gis_inventory", fake_inventory)
    response = TestClient(main.app).get("/api/v1/geospatial/erhin/inventory")
    assert response.status_code == 200
    assert response.json()["datasets"][0]["feature_count"] == 113
