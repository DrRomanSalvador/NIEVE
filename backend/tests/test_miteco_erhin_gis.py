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
    assert SERVICES["glaciers"]["url"].startswith("https://wms.mapama.gob.es/")

def test_erhin_field_campaign_join_requires_exact_code_and_preserves_quality_flags():
    from app.miteco_erhin_gis import join_erhin_field_campaigns_to_gis

    field = {
        "source_id":"MITECO_ERHIN_FIELD_CAMPAIGN_2013_2014",
        "source_status":"PROVISIONAL_SUBJECT_TO_REVIEW",
        "source_urls":["https://example.test/erhin-report.pdf"],
        "campaigns":[{
            "campaign_id":"ERHIN_2014_02_22","measured_at":"2014-02-22",
            "observations":[
                {"station_code":"6001","station_name":"Anayet","elevation_m":2250,
                 "snow_depth_cm":405,"observation_status":"MEASURED"},
                {"station_code":"6002","station_name":"Espelunciecha","elevation_m":1790,
                 "snow_depth_cm":None,"source_value_cm":-10,"observation_status":"UNREAD"},
                {"station_code":"6004","station_name":"Gulillas","elevation_m":1700,
                 "snow_depth_cm":300,"observation_status":"MEASURED",
                 "name_conflict":True,"quality_flag":"VISIBILITY_QUALIFIER_REVIEW_REQUIRED"},
            ],
        }],
    }
    gis = {
        "status":"AVAILABLE","source_id":"MITECO_ERHIN_GIS",
        "retrieved_at_utc":"2026-12-15T00:00:00+00:00",
        "datasets":[{
            "dataset":"ERHIN snow stakes",
            "features":[
                {"feature_id":"p-6001","properties":{"CODIGO":"6001","NOMBRE":"Anayet"},
                 "geometry":{"type":"Point","coordinates_native":[[700000,4700000]],
                             "crs":"EPSG:25830"}},
                {"feature_id":"p-6004","properties":{"CODIGO":"6004","NOMBRE":"Gulillas"},
                 "geometry":{"type":"Point","coordinates_native":[[700100,4700100]],
                             "crs":"EPSG:25830"}},
            ],
        }],
    }
    result = join_erhin_field_campaigns_to_gis(field, gis)
    assert result["matched_point_count"] == 2
    assert result["eligible_independent_point_validation_count"] == 1
    anayet, espelunciecha, gulillas = result["observations"]
    assert anayet["spatial_match_status"] == "MATCHED"
    assert anayet["spatial_match_method"] == "EXACT_STATION_CODE"
    assert -180 <= anayet["coordinates_wgs84"]["longitude"] <= 180
    assert anayet["eligible_for_independent_point_validation"] is True
    assert espelunciecha["spatial_match_status"] == "NO_EXACT_MATCH"
    assert espelunciecha["eligible_for_independent_point_validation"] is False
    assert gulillas["spatial_match_status"] == "MATCHED"
    assert gulillas["eligible_for_independent_point_validation"] is False
    assert gulillas["validation_exclusion_reason"] == "SOURCE_QUALITY_FLAG_REQUIRES_REVIEW"


def test_erhin_name_fallback_requires_unique_non_conflicted_name():
    from app.miteco_erhin_gis import join_erhin_field_campaigns_to_gis

    field = {
        "source_id":"ERHIN_TEST","source_status":"PROVISIONAL",
        "campaigns":[{"campaign_id":"c","measured_at":"2014-02-22","observations":[{
            "station_code":"6001","station_name":"Anayet","snow_depth_cm":100,
            "observation_status":"MEASURED",
        }]}],
    }
    feature = {"feature_id":"p1","properties":{"NOMBRE":"Anayet"},
               "geometry":{"type":"Point","coordinates_native":[[700000,4700000]],
                           "crs":"EPSG:25830"}}
    gis = {"status":"AVAILABLE","datasets":[{"dataset":"ERHIN snow stakes","features":[feature]}]}
    unique = join_erhin_field_campaigns_to_gis(field, gis)
    assert unique["observations"][0]["spatial_match_method"] == "EXACT_NORMALISED_NAME"

    duplicate = {**feature,"feature_id":"p2"}
    gis["datasets"][0]["features"].append(duplicate)
    ambiguous = join_erhin_field_campaigns_to_gis(field, gis)
    assert ambiguous["observations"][0]["spatial_match_status"] == "AMBIGUOUS_MATCH"
    assert ambiguous["observations"][0]["coordinates_wgs84"] is None


def test_erhin_name_conflicts_are_never_joined_by_name_only():
    from app.miteco_erhin_gis import join_erhin_field_campaigns_to_gis

    field = {
        "source_id":"ERHIN_TEST","campaigns":[{
            "campaign_id":"c","measured_at":"2014-02-22","observations":[{
                "station_code":"6004","station_name":"Gulillas","snow_depth_cm":300,
                "observation_status":"MEASURED","name_conflict":True,
            }],
        }],
    }
    gis = {"status":"AVAILABLE","datasets":[{
        "dataset":"ERHIN snow stakes",
        "features":[{"feature_id":"p","properties":{"NOMBRE":"Gulillas"},
                     "geometry":{"type":"Point","coordinates_native":[[700000,4700000]],
                                 "crs":"EPSG:25830"}}],
    }]}
    result = join_erhin_field_campaigns_to_gis(field, gis)
    assert result["observations"][0]["spatial_match_status"] == "NO_EXACT_MATCH"


def test_erhin_georeferenced_field_api_uses_exact_join(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    monkeypatch.setattr(main, "load_erhin_field_campaigns", lambda: {
        "source_id":"ERHIN_TEST","campaigns":[{"campaign_id":"c","measured_at":"2014-02-22",
        "observations":[{"station_code":"6001","station_name":"Anayet","snow_depth_cm":100,
                         "observation_status":"MEASURED"}]}],
    })
    async def fake_inventory():
        return {"status":"AVAILABLE","source_id":"MITECO_ERHIN_GIS","datasets":[{
            "dataset":"ERHIN snow stakes","features":[{
                "feature_id":"p","properties":{"CODIGO":"6001"},
                "geometry":{"type":"Point","coordinates_native":[[700000,4700000]],
                            "crs":"EPSG:25830"},
            }],
        }]}
    monkeypatch.setattr(main,"fetch_miteco_erhin_gis_inventory",fake_inventory)
    response=TestClient(main.app).get("/api/v1/observations/erhin/field-campaigns/georeferenced")
    assert response.status_code==200
    assert response.json()["matched_point_count"]==1
    assert response.json()["eligible_independent_point_validation_count"]==1


def test_miteco_erhin_wms_fetch_uses_system_ssl_context(monkeypatch):
    import asyncio
    import ssl
    import app.miteco_erhin_gis as gis

    class FakeResponse:
        status_code = 200
        content = b'<WMS_Capabilities><Capability><Layer queryable="1"><Name>erhin:test</Name><Title>ERHIN test</Title><CRS>EPSG:25830</CRS></Layer></Capability></WMS_Capabilities>'
        text = content.decode("utf-8")

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, **kwargs):
            assert isinstance(kwargs.get("verify"), ssl.SSLContext)

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None):
            return FakeResponse()

    monkeypatch.setattr(gis.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(gis, "_cache", None)
    result = asyncio.run(gis.fetch_miteco_erhin_wms_layers(force_refresh=True))
    assert result["status"] == "AVAILABLE"
    assert len(result["services"]) == len(gis.SERVICES)
    assert result["services"][0]["layers"][0]["queryable"] is True


def test_miteco_erhin_wms_feature_info_uses_published_queryable_layer_and_crs84_axis_order(monkeypatch):
    import asyncio
    import app.miteco_erhin_gis as gis

    class FakeResponse:
        status_code = 200
        text = '{"features":[{"properties":{"name":"Bachimaña","code":"N004"}}]}'

        def raise_for_status(self):
            return None

        def json(self):
            return {"features": [{"properties": {"name": "Bachimaña", "code": "N004"}}]}

    class FakeClient:
        last_params = None

        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None):
            self.last_params = params
            return FakeResponse()

    fake_client = FakeClient()
    monkeypatch.setattr(gis.httpx, "AsyncClient", lambda **kwargs: fake_client)

    async def fake_catalogue():
        return {"services": [{
            "service_id": "telenivometers", "status": "AVAILABLE",
            "url": "https://gis.miteco.gob.es/geoserver/agua/Telenivometros_Erhin/wms",
            "layers": [{"name": "agua:Telenivometros_Erhin", "queryable": True, "crs": ["CRS:84"]}],
        }]}

    monkeypatch.setattr(gis, "fetch_miteco_erhin_wms_layers", fake_catalogue)
    result = asyncio.run(gis.fetch_miteco_erhin_wms_feature_info([
        {"id": "N004", "lat": 42.79, "lon": -0.22},
    ]))
    assert result["status"] == "QUERIED"
    assert result["results"][0]["feature_count"] == 1
    assert result["results"][0]["status"] == "FEATURES_RETURNED_IN_SEARCH_WINDOW"
    assert result["results"][0]["query_count"] == 9
    assert fake_client.last_params["CRS"] == "CRS:84"
    assert fake_client.last_params["BBOX"].split(",")[0:1] == ["-0.24"]
    assert fake_client.last_params["I"] == "75"
    assert fake_client.last_params["J"] == "75"
    assert {(item["i"], item["j"]) for item in result["results"][0]["queries"]} == {
        (i, j) for i in (25, 50, 75) for j in (25, 50, 75)
    }


def test_miteco_erhin_wms_feature_info_does_not_query_non_queryable_layer(monkeypatch):
    import asyncio
    import app.miteco_erhin_gis as gis

    async def fake_catalogue():
        return {"services": [{
            "service_id": "telenivometers", "status": "AVAILABLE",
            "url": "https://gis.miteco.gob.es/geoserver/agua/Telenivometros_Erhin/wms",
            "layers": [{"name": "agua:Telenivometros_Erhin", "queryable": False}],
        }]}

    monkeypatch.setattr(gis, "fetch_miteco_erhin_wms_layers", fake_catalogue)
    result = asyncio.run(gis.fetch_miteco_erhin_wms_feature_info([
        {"id": "N004", "lat": 42.79, "lon": -0.22},
    ]))
    assert result["status"] == "LAYER_NOT_QUERYABLE"
    assert result["results"] == []


def test_miteco_erhin_wms_feature_info_can_query_snow_stakes_layer(monkeypatch):
    import asyncio
    import app.miteco_erhin_gis as gis

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"features": [{"id": "Pertigas_Erhin.6011", "properties": {"codigo": "6011", "nombre": "Bachimaña"}}]}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None):
            return FakeResponse()

    monkeypatch.setattr(gis.httpx, "AsyncClient", lambda **kwargs: FakeClient())

    async def fake_catalogue():
        return {"services": [{
            "service_id": "snow_stakes", "status": "AVAILABLE",
            "url": "https://gis.miteco.gob.es/geoserver/agua/Pertigas_Erhin/wms",
            "layers": [{"name": "agua:Pertigas_Erhin", "queryable": True, "crs": ["CRS:84"]}],
        }]}

    monkeypatch.setattr(gis, "fetch_miteco_erhin_wms_layers", fake_catalogue)
    result = asyncio.run(gis.fetch_miteco_erhin_wms_feature_info(
        [{"id": "N004", "lat": 42.79, "lon": -0.22}],
        service_id="snow_stakes",
    ))
    assert result["status"] == "QUERIED"
    assert result["service_id"] == "snow_stakes"
    assert result["results"][0]["service_id"] == "snow_stakes"
    assert result["results"][0]["feature_count"] == 1
