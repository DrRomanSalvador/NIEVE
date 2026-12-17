from datetime import datetime, timezone

import pytest

from app.aragon_avalanche import parse_aragon_avalanche_caaml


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
    assert result["bulletins"][0]["validity"] == {
        "start": "2026-12-17T16:00:00Z",
        "end": "2026-12-18T16:00:00Z",
    }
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


def test_fetch_uses_published_albina_date_and_aragon_parent_region(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import app.aragon_avalanche as adapter

    calls = []

    class MockResponse:
        def __init__(self, *, url, text="", payload=None):
            self.url = url
            self.text = text
            self.content = text.encode("utf-8")
            self.status_code = 200
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    class MockClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None, headers=None):
            calls.append((url, params, headers))
            if url == adapter.LATEST_URL:
                return MockResponse(
                    url=url,
                    payload={"date": "2026-12-17T17:00:00Z"},
                )
            assert url == adapter.CAAML_URL
            assert params == {"date": "2026-12-17", "regions": "XA", "lang": "es"}
            return MockResponse(url="https://api.avalanche.report/albina/api/bulletins/caaml?date=2026-12-17", text=FIXTURE)

    monkeypatch.setattr(adapter.httpx, "AsyncClient", lambda **kwargs: MockClient())
    result = asyncio.run(adapter.fetch_aragon_avalanche_bulletin())

    assert result["status"] == "AVAILABLE"
    assert result["bulletin_date"] == "2026-12-17"
    assert result["region_id"] == "XA"
    assert result["latest_http_status"] == 200
    assert result["http_status"] == 200
    assert len(calls) == 2


def test_fetch_fails_closed_when_albina_latest_has_no_date(monkeypatch):
    import asyncio
    import app.aragon_avalanche as adapter

    class MockResponse:
        status_code = 200
        content = b'{"unexpected":"shape"}'

        def raise_for_status(self):
            return None

        def json(self):
            return {"unexpected": "shape"}

    class MockClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, *args, **kwargs):
            return MockResponse()

    monkeypatch.setattr(adapter.httpx, "AsyncClient", lambda **kwargs: MockClient())
    result = asyncio.run(adapter.fetch_aragon_avalanche_bulletin())
    assert result["status"] == "UNAVAILABLE"
    assert result["error_code"] == "ARAGON_LATEST_DATE_MISSING_OR_INVALID"
    assert result["bulletins"] == []
