from datetime import date

import pytest

from app.clms_hr_wsi import (
    PRODUCTS,
    build_clms_odata_params,
    parse_clms_catalogue_page,
    validate_clms_query,
    discover_clms_csv_catalogue_files,
)


def test_clms_catalogue_query_covers_all_seven_official_snow_product_families():
    start, end, selected = validate_clms_query(
        -0.8, 42.5, 0.1, 43.2, "2016-09-01", "2025-12-31",
        "FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC",
    )
    assert start == "2016-09-01"
    assert end == "2025-12-31"
    assert len(selected) == 7
    params = build_clms_odata_params(-0.8, 42.5, 0.1, 43.2, start, end, selected)
    assert params["$top"] == 100
    assert "OData.CSC.Intersects" in params["$filter"]
    for product in PRODUCTS.values():
        assert product["dataset_id"] in params["$filter"]


@pytest.mark.parametrize(
    "bounds,dates,types,expected",
    [
        ((-0.8, 42.5, -0.8, 43.2), ("2016-09-01", "2025-12-31"), "FSC", "bbox_must_be_valid"),
        ((-0.8, 42.5, 0.1, 43.2), ("2015-09-01", "2025-12-31"), "FSC", "archive_starts"),
        ((-0.8, 42.5, 0.1, 43.2), ("2025-12-31", "2016-09-01"), "FSC", "must_not_precede"),
        ((-0.8, 42.5, 0.1, 43.2), ("2016-09-01", "2025-12-31"), "UNKNOWN", "unsupported"),
    ],
)
def test_clms_query_validation_fails_closed(bounds, dates, types, expected):
    with pytest.raises(ValueError, match=expected):
        validate_clms_query(*bounds, *dates, types)


def test_clms_catalogue_page_extracts_product_tile_metadata_without_claiming_snow_depth():
    payload = {
        "value": [{
            "Id": "c09af662-4739-48a6-b769-dcbb81715c83",
            "Name": "CLMS_WSI_FSC_020m_T32TLS_20260425T103811_S2A_V200",
            "ContentDate": {
                "Start": "2026-04-25T10:38:11.000Z",
                "End": "2026-04-25T10:38:11.000Z",
            },
            "PublicationDate": "2026-04-26T00:00:00.000Z",
        }],
        "@odata.count": 1,
    }
    products, next_link, count = parse_clms_catalogue_page(payload)
    assert next_link is None
    assert count == 1
    assert products[0]["product_type"] == "FSC"
    assert products[0]["resolution_m"] == 20
    assert products[0]["support"] == "SATELLITE_PRODUCT_TILE"
    assert products[0]["data_semantics"] == "SATELLITE_FRACTIONAL_SNOW_COVER"
    assert "snow_depth_cm" not in products[0]


def test_clms_catalogue_rejects_untrusted_pagination_host():
    with pytest.raises(ValueError, match="next_link_host_rejected"):
        parse_clms_catalogue_page({
            "value": [],
            "@odata.nextLink": "https://evil.example/odata/v1/Products?$skip=100",
        })


def test_clms_api_endpoint_validates_bbox_and_exposes_metadata_only(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_search(**kwargs):
        return {
            "status": "AVAILABLE",
            "source_id": "COPERNICUS_CLMS_HR_WSI",
            "download_status": "LISTA_SIN_CLAVE",
            "products_returned": 1,
            "products": [{"product_type": "FSC", "support": "SATELLITE_PRODUCT_TILE"}],
        }

    monkeypatch.setattr(main, "search_clms_hr_wsi_catalogue", fake_search)
    client = TestClient(main.app)
    response = client.get(
        "/api/v1/satellite/clms/hr-wsi/catalogue",
        params={
            "west": -0.8, "south": 42.5, "east": 0.1, "north": 43.2,
            "start_date": "2016-09-01", "end_date": "2025-12-31",
        },
    )
    assert response.status_code == 200
    assert response.json()["source_id"] == "COPERNICUS_CLMS_HR_WSI"
    assert response.json()["download_status"] == "LISTA_SIN_CLAVE"
    invalid = client.get(
        "/api/v1/satellite/clms/hr-wsi/catalogue",
        params={"west": 1, "south": 43, "east": -1, "north": 42},
    )
    assert invalid.status_code == 422


def test_clms_search_follows_only_catalogue_pagination_and_reports_completeness(monkeypatch):
    import asyncio
    import httpx
    import app.clms_hr_wsi as module

    pages = [
        {
            "value": [{
                "Id": "id-1",
                "Name": "CLMS_WSI_FSC_020m_T32TLS_20260425T103811_S2A_V200",
                "ContentDate": {"Start": "2026-04-25T10:38:11Z", "End": "2026-04-25T10:38:11Z"},
            }],
            "@odata.nextLink": "https://catalogue.dataspace.copernicus.eu/odata/v1/Products?$skip=100",
            "@odata.count": 2,
        },
        {
            "value": [{
                "Id": "id-2",
                "Name": "CLMS_WSI_GFSC_060m_T32TMS_20260423P7D_COMB_V102",
                "ContentDate": {"Start": "2026-04-23T00:00:00Z", "End": "2026-04-23T23:59:59Z"},
            }],
            "@odata.count": 2,
        },
    ]
    requested = []

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.index = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None):
            requested.append((url, params))
            payload = pages[self.index]
            self.index += 1
            return FakeResponse(payload)

    monkeypatch.setattr(module.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(module.search_clms_hr_wsi_catalogue(
        west=-0.8, south=42.5, east=0.1, north=43.2,
        start_date="2016-09-01", end_date="2026-12-15",
        product_types="FSC,GFSC", max_results=10, force_refresh=True,
    ))
    assert len(requested) == 2
    assert result["pages_read"] == 2
    assert result["products_returned"] == 2
    assert result["coverage_complete_for_query"] is True
    assert {item["product_type"] for item in result["products"]} == {"FSC", "GFSC"}
    assert result["download_status"] == "LISTA_SIN_CLAVE"


def test_clms_public_csv_catalogue_index_is_discovered_without_raster_credentials(monkeypatch):
    import asyncio
    import app.clms_hr_wsi as module

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "@odata.count": 1,
                "value": [{
                    "id": "csv-id-1",
                    "display_name": "CLMS_FSC_catalogue.csv",
                    "file_size": 1024,
                    "sha256_hash": "a" * 64,
                    "collection": {"display_name": "CLMS"},
                    "attributes": {
                        "dataset_id": PRODUCTS["FSC"]["dataset_id"],
                        "fileformat": "csv",
                    },
                }],
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None):
            assert url == module.CSV_CATALOGUE_URL
            assert params["$filter"].startswith("Collection/Name eq 'CLMS'")
            return FakeResponse()

    monkeypatch.setattr(module.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(discover_clms_csv_catalogue_files(
        product_types="FSC", force_refresh=True
    ))
    assert result["catalogue_files_found"] == 1
    assert result["catalogue_files"][0]["product_type"] == "FSC"
    assert result["csv_catalogue_download_requires_auth"] is False
    assert result["raster_download_status"] == "LISTA_SIN_CLAVE"


def test_clms_public_csv_catalogue_endpoint_is_read_only(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_catalogue(product_types="FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC"):
        return {
            "status": "AVAILABLE",
            "source_id": "COPERNICUS_CLMS_HR_WSI",
            "csv_catalogue_download_requires_auth": False,
            "raster_download_status": "LISTA_SIN_CLAVE",
            "catalogue_files_found": 1,
        }

    monkeypatch.setattr(main, "discover_clms_csv_catalogue_files", fake_catalogue)
    response = TestClient(main.app).get("/api/v1/satellite/clms/hr-wsi/catalogue-files?product_types=FSC")
    assert response.status_code == 200
    assert response.json()["csv_catalogue_download_requires_auth"] is False
