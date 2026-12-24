import asyncio
from datetime import datetime, timezone

import pytest

from app.aragon_avalanche import fetch_aragon_avalanche_bulletin, parse_aragon_avalanche_caaml


FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<observations xmlns="http://caaml.org/Schemas/V5.0/Profiles/BulletinEAWS">
  <Bulletin>
    <validTime><TimePeriod><beginPosition>2026-12-17T16:00:00Z</beginPosition>
    <endPosition>2026-12-18T16:00:00Z</endPosition></TimePeriod></validTime>
    <bulletinResultsOf><BulletinMeasurements>
      <dangerRatings><DangerRating>
        <validElevation href="#ElevationRange_2300Hi"/>
        <mainValue>3</mainValue>
      </DangerRating></dangerRatings>
      <avProblems><AvProblem>
        <type>wind slab</type>
        <validAspect href="#AspectRange_N"/>
        <validAspect href="#AspectRange_NE"/>
        <validElevation href="#ElevationRange_2300Hi"/>
        <avalancheSize>2</avalancheSize>
      </AvProblem></avProblems>
    </BulletinMeasurements></bulletinResultsOf>
    <locRef href="#ARAGON_REGION_01"/>
  </Bulletin>
</observations>
"""


def test_aragon_caaml_preserves_regional_danger_and_problem_references():
    result = parse_aragon_avalanche_caaml(
        FIXTURE, fetched_at=datetime(2026, 12, 17, 16, tzinfo=timezone.utc)
    )
    assert result["status"] == "AVAILABLE"
    assert result["scope"] == "REGIONAL_ARAGON_AVALANCHE_BULLETIN"
    assert result["bulletins"][0]["danger_ratings"] == [{
        "danger_level": "3",
        "elevation_refs": ["ElevationRange_2300Hi"],
        "aspect_refs": [],
    }]
    problem = result["bulletins"][0]["avalanche_problems"][0]
    assert problem["problem_type"] == "wind slab"
    assert problem["aspect_refs"] == ["AspectRange_N", "AspectRange_NE"]
    assert problem["elevation_refs"] == ["ElevationRange_2300Hi"]
    assert problem["size"] == "2"
    assert result["bulletins"][0]["region_refs"] == ["ARAGON_REGION_01"]
    assert len(result["payload_sha256"]) == 64


def test_aragon_caaml_empty_bulletin_is_not_zero_danger():
    result = parse_aragon_avalanche_caaml("<observations/>")
    assert result["status"] == "NO_USABLE_BULLETIN_CONTENT"
    assert result["bulletins"] == []


@pytest.mark.parametrize("payload", [
    "<observations><Bulletin>",
    "<!DOCTYPE x [<!ENTITY e SYSTEM 'file:///etc/passwd'>]><x>&e;</x>",
])
def test_aragon_caaml_rejects_malformed_or_entity_payload(payload):
    with pytest.raises(ValueError):
        parse_aragon_avalanche_caaml(payload)


def test_aragon_caaml_rejects_naive_fetch_timestamp():
    with pytest.raises(ValueError, match="timezone"):
        parse_aragon_avalanche_caaml("<observations/>", fetched_at=datetime(2026, 12, 17))


from httpx import ConnectError, Request, Response, TimeoutException, HTTPStatusError
from app.aragon_avalanche import _source_error_code


@pytest.mark.parametrize(("exc", "expected", "http_status"), [
    (TimeoutException("timed out"), "SOURCE_TIMEOUT", None),
    (ConnectError("connection reset"), "SOURCE_TRANSPORT_ERROR", None),
    (HTTPStatusError("unauthorized", request=Request("GET", "https://example.test"),
                     response=Response(401, request=Request("GET", "https://example.test"))),
     "SOURCE_HTTP_401", 401),
    (UnicodeDecodeError("utf-8", b"\\xff", 0, 1, "invalid start byte"),
     "SOURCE_ENCODING_ERROR", None),
    (ValueError("aragon_caaml_xml_invalid"), "ARAGON_CAAML_XML_INVALID", None),
])
def test_source_failure_diagnostics_are_bounded(exc, expected, http_status):
    assert _source_error_code(exc) == (expected, http_status)


def test_unknown_source_exception_does_not_leak_details():
    assert _source_error_code(RuntimeError("secret header=value")) == (
        "SOURCE_FETCH_OR_PARSE_ERROR", None
    )



def test_aragon_bulletin_is_disabled_for_commercial_mode_without_written_permission(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.delenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", raising=False)

    def network_must_not_be_called(*args, **kwargs):
        raise AssertionError("commercial feed must be blocked before any network request")

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", network_must_not_be_called)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "DISABLED"
    assert result["error_code"] == "COMMERCIAL_REUSE_PERMISSION_REQUIRED"
    assert result["commercial_reuse_authorized"] is False
    assert result["commercial_reuse_status"] == "NOT_AUTHORIZED"
    assert result["bulletins"] == []
    assert result["source_homepage"] == "https://aludes.aragon.es/"
    assert result["license_reference"] == "https://aludes.aragon.es/aviso-legal/"


def test_aragon_bulletin_commercial_fetch_requires_explicit_permission_flag(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", "true")

    class FakeResponse:
        content = FIXTURE.encode("utf-8")
        text = FIXTURE
        status_code = 200

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            assert url == "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml"
            return FakeResponse()

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", FakeClient)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "AVAILABLE"
    assert result["commercial_reuse_authorized"] is True
    assert result["commercial_reuse_status"] == "AUTHORIZED_BY_WRITTEN_PERMISSION"
    assert result["runtime_mode"] == "COMMERCIAL"
    assert result["source_homepage"] == "https://aludes.aragon.es/"


def test_noncommercial_prototype_does_not_claim_commercial_reuse_permission(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    monkeypatch.delenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", raising=False)

    class FakeResponse:
        content = FIXTURE.encode("utf-8")
        text = FIXTURE
        status_code = 200

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            assert url == "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml"
            return FakeResponse()

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", FakeClient)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "AVAILABLE"
    assert result["runtime_mode"] == "NONCOMMERCIAL_PROTOTYPE"
    assert result["commercial_reuse_authorized"] is False
    assert result["commercial_reuse_status"] == "NOT_AUTHORIZED"
