import asyncio
import hashlib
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
    (ValueError("aragon_caaml_xml_encoding_invalid"), "ARAGON_CAAML_XML_ENCODING_INVALID", None),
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
        @property
        def text(self):
            raise AssertionError("HTTP response text decoding must not be used for CAAML")

        encoding = "utf-8"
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


def test_aragon_caaml_uses_xml_declared_encoding_and_hashes_original_bytes():
    xml = FIXTURE.replace('encoding="UTF-8"', 'encoding="ISO-8859-1"')
    xml = xml.replace("<Bulletin>", "<Bulletin><description>nieveñ</description>")
    payload = xml.encode("iso-8859-1")
    result = parse_aragon_avalanche_caaml(payload)

    assert result["status"] == "AVAILABLE"
    assert result["payload_sha256"] == hashlib.sha256(payload).hexdigest()


def test_aragon_caaml_uses_http_charset_when_xml_declaration_is_absent():
    xml = FIXTURE.replace('<?xml version="1.0" encoding="UTF-8"?>', "")
    xml = xml.replace("<Bulletin>", "<Bulletin><description>nieveñ</description>")
    payload = xml.encode("iso-8859-1")
    result = parse_aragon_avalanche_caaml(payload, fallback_encoding="iso-8859-1")

    assert result["status"] == "AVAILABLE"
    assert result["payload_sha256"] == hashlib.sha256(payload).hexdigest()


def test_fetch_aragon_bulletin_uses_raw_bytes_when_http_text_decoder_fails(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    monkeypatch.delenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", raising=False)
    xml = FIXTURE.replace('encoding="UTF-8"', 'encoding="ISO-8859-1"')
    xml = xml.replace("<Bulletin>", "<Bulletin><description>nieveñ</description>")
    payload = xml.encode("iso-8859-1")

    class FakeResponse:
        content = payload
        encoding = "utf-8"  # XML declaration takes precedence over this HTTP hint.
        status_code = 200

        @property
        def text(self):
            raise UnicodeDecodeError("utf-8", payload, 0, 1, "invalid start byte")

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
    assert result["bulletins"]
    assert result["payload_sha256"] == hashlib.sha256(payload).hexdigest()


def test_fetch_aragon_bulletin_uses_http_content_type_charset_without_xml_declaration(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    monkeypatch.delenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", raising=False)
    xml = FIXTURE.replace('<?xml version="1.0" encoding="UTF-8"?>', "")
    xml = xml.replace("<Bulletin>", "<Bulletin><description>nieveñ</description>")
    payload = xml.encode("iso-8859-1")

    class FakeResponse:
        content = payload
        headers = {"content-type": "application/xml; charset=iso-8859-1"}
        status_code = 200

        @property
        def text(self):
            raise AssertionError("HTTP response text decoding must not be used for CAAML")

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
    assert result["payload_sha256"] == hashlib.sha256(payload).hexdigest()


def test_aragon_fetch_reports_safe_stage_for_response_header_decode_failure(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    monkeypatch.delenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", raising=False)

    class FakeResponse:
        content = FIXTURE.encode("utf-8")
        status_code = 200

        @property
        def headers(self):
            raise UnicodeDecodeError("ascii", b"\\xff", 0, 1, "invalid header byte")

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
            return FakeResponse()

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", FakeClient)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "UNAVAILABLE"
    assert result["error_code"] == "SOURCE_ENCODING_ERROR"
    assert result["error_stage"] == "response_headers"
    assert result["error_type"] == "UnicodeDecodeError"
    assert result["encoding_diagnostic"]["encoding"] == "ascii"


def test_aragon_avalanche_http_user_agent_is_ascii(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    monkeypatch.delenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", raising=False)

    class FakeResponse:
        content = FIXTURE.encode("utf-8")
        headers = {"content-type": "application/xml; charset=utf-8"}
        status_code = 200

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            user_agent = kwargs["headers"]["User-Agent"]
            user_agent.encode("ascii")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            return FakeResponse()

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", FakeClient)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "AVAILABLE"
    assert result["http_status"] == 200



def test_aragon_bulletin_falls_back_to_official_english_xml_after_spanish_404(monkeypatch):
    import httpx

    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    calls = []

    class NotFoundResponse:
        status_code = 404
        headers = {}

        def raise_for_status(self):
            request = httpx.Request("GET", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml")
            response = httpx.Response(404, request=request)
            raise httpx.HTTPStatusError("not found", request=request, response=response)

    class ValidResponse:
        status_code = 200
        content = FIXTURE.encode("utf-8")
        headers = {"content-type": "application/xml; charset=utf-8"}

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
            calls.append(url)
            if url.endswith("_es.xml"):
                return NotFoundResponse()
            if url.endswith("_en.xml"):
                return ValidResponse()
            raise AssertionError(f"unexpected language fallback: {url}")

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", FakeClient)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "AVAILABLE"
    assert result["source_language"] == "en"
    assert result["source_url"].endswith("_en.xml")
    assert result["failed_language_attempts"] == [{
        "language": "es",
        "source_url": "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml",
        "http_status": 404,
    }]
    assert calls == [
        "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml",
        "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_en.xml",
    ]



def test_aragon_bulletin_remains_unavailable_when_all_official_languages_return_404(monkeypatch):
    import httpx

    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    calls = []

    class NotFoundResponse:
        status_code = 404
        headers = {}

        def __init__(self, url):
            self.url = url

        def raise_for_status(self):
            request = httpx.Request("GET", self.url)
            response = httpx.Response(404, request=request)
            raise httpx.HTTPStatusError("not found", request=request, response=response)

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            calls.append(url)
            return NotFoundResponse(url)

    monkeypatch.setattr("app.aragon_avalanche.httpx.AsyncClient", FakeClient)
    result = asyncio.run(fetch_aragon_avalanche_bulletin())

    assert result["status"] == "UNAVAILABLE"
    assert result["error_code"] == "SOURCE_HTTP_404"
    assert result["http_status"] == 404
    assert len(result["failed_language_attempts"]) == 7
    assert result["bulletins"] == []
    assert len(calls) == 7
