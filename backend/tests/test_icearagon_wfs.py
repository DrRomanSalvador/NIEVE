import json

import pytest

from app.icearagon_wfs import parse_icearagon_wfs_capabilities, parse_icearagon_ski_station_geojson


CAPABILITIES = """<?xml version="1.0"?>
<wfs:WFS_Capabilities xmlns:wfs="http://www.opengis.net/wfs/2.0">
  <wfs:FeatureTypeList>
    <wfs:FeatureType>
      <wfs:Name>oma:OMA_Estaciones_esqui</wfs:Name>
      <wfs:Title>Observatorio de la Montaña de Aragón - Estaciones de esquí</wfs:Title>
      <wfs:DefaultCRS>urn:ogc:def:crs:EPSG::25830</wfs:DefaultCRS>
    </wfs:FeatureType>
  </wfs:FeatureTypeList>
</wfs:WFS_Capabilities>""".encode("utf-8")


def test_icearagon_capabilities_discovers_official_ski_resort_feature_type():
    items = parse_icearagon_wfs_capabilities(CAPABILITIES)
    assert len(items) == 1
    assert items[0]["name"] == "oma:OMA_Estaciones_esqui"
    assert items[0]["default_crs"] == "urn:ogc:def:crs:EPSG::25830"


def test_icearagon_geojson_preserves_official_geometry_and_license_gate():
    features = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "id": "oma.1",
            "geometry": {"type": "Point", "coordinates": [710000, 4738000]},
            "properties": {"nombre": "Formigal-Panticosa"},
        }],
    }
    feature_type = {"name": "oma:OMA_Estaciones_esqui", "title": "Official ski resort inventory",
                    "default_crs": "urn:ogc:def:crs:EPSG::25830"}
    result = parse_icearagon_ski_station_geojson(json.dumps(features).encode(), feature_type)
    assert result["status"] == "AVAILABLE"
    assert result["features_count"] == 1
    assert result["features"][0]["geometry"]["coordinates"] == [710000, 4738000]
    assert result["source_crs"] == "urn:ogc:def:crs:EPSG::25830"
    assert result["commercial_use_permitted"] is False
    assert "not an individual piste/lift GIS" in result["notice"]


def test_icearagon_geojson_rejects_non_feature_collection():
    with pytest.raises(ValueError, match="not_feature_collection"):
        parse_icearagon_ski_station_geojson(b'{"type":"Feature"}', {"name":"x"})


def test_icearagon_ski_station_api_exposes_official_features(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_layer():
        return {"status": "AVAILABLE", "source_id": "ICEARAGON_OMA_SKISTATIONS",
                "features_count": 1, "features": [{"type": "Feature", "properties": {"nombre": "Formigal-Panticosa"}}]}

    monkeypatch.setattr(main, "fetch_icearagon_ski_stations", fake_layer)
    response = TestClient(main.app).get("/api/v1/geospatial/icearagon/ski-stations")
    assert response.status_code == 200
    assert response.json()["source_id"] == "ICEARAGON_OMA_SKISTATIONS"
    assert response.json()["features_count"] == 1


def test_icearagon_wfs_catalogue_flags_ski_layers_only_as_candidates():
    capabilities = CAPABILITIES.replace(
        b"</wfs:FeatureTypeList>",
        b"""<wfs:FeatureType>
          <wfs:Name>ski:Pistas_esqui</wfs:Name>
          <wfs:Title>Pistas de esquí</wfs:Title>
          <wfs:DefaultCRS>EPSG:25830</wfs:DefaultCRS>
        </wfs:FeatureType></wfs:FeatureTypeList>""",
    )
    items = parse_icearagon_wfs_capabilities(capabilities)
    candidate = next(item for item in items if "Pistas" in item["title"])
    assert candidate["name"] == "ski:Pistas_esqui"
    assert candidate["default_crs"] == "EPSG:25830"


def test_icearagon_wfs_feature_catalogue_api_preserves_candidate_status(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_catalogue():
        return {
            "status": "AVAILABLE",
            "source_id": "ICEARAGON_WFS_CATALOGUE",
            "feature_types_count": 2,
            "ski_related_candidates_count": 1,
            "ski_related_candidates": [{
                "name": "ski:Pistas_esqui",
                "classification": "CANDIDATE_REQUIRES_SCHEMA_AND_GEOMETRY_REVIEW",
            }],
        }

    monkeypatch.setattr(main, "discover_icearagon_wfs_feature_types", fake_catalogue)
    response = TestClient(main.app).get("/api/v1/geospatial/icearagon/wfs/catalogue")
    assert response.status_code == 200
    assert response.json()["ski_related_candidates_count"] == 1
    assert response.json()["ski_related_candidates"][0]["classification"] == "CANDIDATE_REQUIRES_SCHEMA_AND_GEOMETRY_REVIEW"
