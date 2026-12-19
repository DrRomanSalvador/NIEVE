"""Provider-neutral contract and fail-closed priority fallback resolver."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

COMMERCIAL_ALLOWED = {"OK_COMERCIAL", "SOLO_ATRIBUCION"}

@dataclass(frozen=True)
class ProviderResult:
    provider: str
    variable: str
    data_type: str
    data: Any
    fetched_at: str
    valid_at: str | None
    licence_status: str
    attribution: str | None
    stale: bool = False
    fallback: bool = False
    status: str = "AVAILABLE"

    def as_dict(self) -> dict:
        return {
            "provider": self.provider, "variable": self.variable,
            "data_type": self.data_type, "data": self.data,
            "fetched_at": self.fetched_at, "valid_at": self.valid_at,
            "licence_status": self.licence_status, "attribution": self.attribution,
            "stale": self.stale, "fallback": self.fallback, "status": self.status,
        }

class WeatherProvider(Protocol):
    provider_id: str
    licence_status: str
    commercial_enabled: bool
    async def current(self, **kwargs) -> ProviderResult: ...
    async def forecast(self, **kwargs) -> ProviderResult: ...
    async def historical(self, **kwargs) -> ProviderResult: ...
    async def snow(self, **kwargs) -> ProviderResult: ...
    async def health(self) -> dict: ...

class FallbackResolver:
    def __init__(self, providers: dict[str, WeatherProvider], priorities: dict[str, list[str]]):
        self.providers = providers
        self.priorities = priorities

    async def resolve(self, variable: str, method: str, *, commercial: bool = False, **kwargs) -> dict:
        if method not in {"current", "forecast", "historical", "snow"}:
            raise ValueError("unsupported_weather_method")
        failures = []
        for provider_id in self.priorities.get(variable, []):
            provider = self.providers.get(provider_id)
            if provider is None:
                continue
            if commercial and (not provider.commercial_enabled or provider.licence_status not in COMMERCIAL_ALLOWED):
                failures.append({"provider": provider_id, "reason": "commercial_use_not_authorized"})
                continue
            try:
                result = await getattr(provider, method)(**kwargs)
                if not isinstance(result, ProviderResult) or result.data is None:
                    raise RuntimeError("provider_returned_no_data")
                payload = result.as_dict()
                payload["fallback"] = bool(failures)
                payload["fallback_reason"] = failures or None
                return payload
            except Exception as exc:
                failures.append({"provider": provider_id, "reason": type(exc).__name__})
        return {
            "provider": None, "variable": variable, "data_type": method,
            "data": None, "fetched_at": datetime.now(timezone.utc).isoformat(),
            "valid_at": None, "licence_status": "UNAVAILABLE", "attribution": None,
            "stale": False, "fallback": bool(failures), "fallback_reason": failures,
            "status": "UNAVAILABLE", "display": "no disponible",
        }
