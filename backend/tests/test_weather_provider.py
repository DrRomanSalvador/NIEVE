import asyncio

from app import weather_provider as wp


class _FakeProvider(wp.BaseProvider):
    source_id = "fake"
    licence_status = "OK_COMERCIAL"

    async def current(self, **kwargs):
        return wp.ProviderResponse(
            source=self.source_id, variable=kwargs["variable"],
            data_class="OBSERVATION", data={"value": 4.2},
            fetched_at="2026-12-19T10:00:00+00:00",
            valid_at="2026-12-19T09:00:00+00:00",
            licence_status=self.licence_status, attribution="Test source",
        )


class _UnavailableProvider(wp.BaseProvider):
    source_id = "missing"
    licence_status = "OK_COMERCIAL"


def test_resolve_data_uses_next_provider_and_marks_fallback(monkeypatch):
    monkeypatch.setitem(wp.PROVIDERS, "missing", _UnavailableProvider())
    monkeypatch.setitem(wp.PROVIDERS, "fake", _FakeProvider())
    result = asyncio.run(wp.resolve_data(
        "temperature", "current",
        priority={"temperature": ("missing", "fake")},
    ))
    assert result["status"] == "AVAILABLE"
    assert result["source"] == "fake"
    assert result["fallback"] is True
    assert result["provider_attempts"][0]["source"] == "missing"


def test_resolve_data_returns_unavailable_not_zero(monkeypatch):
    monkeypatch.setitem(wp.PROVIDERS, "missing", _UnavailableProvider())
    result = asyncio.run(wp.resolve_data(
        "temperature", "current",
        priority={"temperature": ("missing",)},
    ))
    assert result["status"] == "UNAVAILABLE"
    assert result["data"] is None
    assert result["label"] == "no disponible"


def test_commercial_mode_skips_noncommercial_provider(monkeypatch):
    class _Free(wp.BaseProvider):
        source_id = "open_meteo_free"
        licence_status = "SOLO_NO_COMERCIAL"

        async def forecast(self, **kwargs):
            raise AssertionError("commercial build must not call this provider")

    monkeypatch.setitem(wp.PROVIDERS, "open_meteo_free", _Free())
    result = asyncio.run(wp.resolve_data(
        "forecast", "forecast", commercial=True,
        priority={"forecast": ("open_meteo_free",)},
    ))
    assert result["status"] == "UNAVAILABLE"
    assert result["data"] is None
    assert result["provider_attempts"][0]["reason"] == "commercial_license_gate"


def test_provider_health_does_not_claim_upstream_is_live():
    result = asyncio.run(wp.provider_health(commercial=True))
    blocked = {item["source"] for item in result["providers"] if item["connector_status"] == "BLOCKED_BY_LICENSE"}
    assert {"open_meteo_free", "erhin_field", "che_saih", "aramon"} <= blocked
    assert result["commercial_mode"] is True
