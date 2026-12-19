from app.weather_provider import FallbackResolver, ProviderResult

class FakeProvider:
    def __init__(self, provider_id, data=None, licence="OK_COMERCIAL", fail=False):
        self.provider_id, self.data, self.licence_status, self.fail = provider_id, data, licence, fail
        self.commercial_enabled = licence in {"OK_COMERCIAL", "SOLO_ATRIBUCION"}
    async def _result(self, method, **kwargs):
        if self.fail or self.data is None: raise RuntimeError("provider_failed")
        return ProviderResult(self.provider_id, kwargs.get("variable", "snow"), method,
            self.data, "2026-12-19T00:00:00+00:00", None, self.licence_status, "source attribution")
    async def current(self, **kwargs): return await self._result("current", **kwargs)
    async def forecast(self, **kwargs): return await self._result("forecast", **kwargs)
    async def historical(self, **kwargs): return await self._result("historical", **kwargs)
    async def snow(self, **kwargs): return await self._result("snow", **kwargs)
    async def health(self): return {"status": "OK"}

def test_fallback_uses_second_provider_and_marks_it():
    import asyncio
    resolver = FallbackResolver({"p1": FakeProvider("p1", fail=True), "p2": FakeProvider("p2", {"depth_cm": 42})}, {"snow": ["p1", "p2"]})
    result = asyncio.run(resolver.resolve("snow", "snow", commercial=True))
    assert result["provider"] == "p2" and result["fallback"] is True
    assert result["data"] == {"depth_cm": 42}

def test_commercial_resolver_skips_blocked_provider():
    import asyncio
    resolver = FallbackResolver({"free": FakeProvider("free", {"v": 1}, "BLOQUEADA"), "paid": FakeProvider("paid", {"v": 2})}, {"temperature": ["free", "paid"]})
    result = asyncio.run(resolver.resolve("temperature", "forecast", commercial=True))
    assert result["provider"] == "paid" and result["data"] == {"v": 2}

def test_no_data_is_unavailable_not_zero():
    import asyncio
    result = asyncio.run(FallbackResolver({"empty": FakeProvider("empty")}, {"snow": ["empty"]}).resolve("snow", "snow", commercial=True))
    assert result["status"] == "UNAVAILABLE" and result["data"] is None
    assert result["display"] == "no disponible"
