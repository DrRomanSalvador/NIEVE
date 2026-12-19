"""Multi-source data-provider boundary with per-variable failover and provenance.

This module deliberately does not convert unlike products into one another:
station observations, numerical forecasts, reanalysis, satellite snow cover and
field campaigns retain their own data_class and temporal/spatial support.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Protocol


COMMERCIAL_BLOCKED = {"BLOQUEADA", "SOLO_NO_COMERCIAL"}
SOURCE_STATUS = {
    "aemet": "SOLO_ATRIBUCION",
    "ecmwf_open_data": "SOLO_ATRIBUCION",
    "era5_land": "SOLO_ATRIBUCION",
    "cerra": "SOLO_ATRIBUCION",
    "clms": "OK_COMERCIAL",
    "erhin_gis": "SOLO_ATRIBUCION",
    "erhin_field": "BLOQUEADA",
    "che_saih": "BLOQUEADA",
    "aramon": "BLOQUEADA",
    "open_meteo_free": "SOLO_NO_COMERCIAL",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ProviderResponse:
    source: str
    variable: str
    data_class: str
    data: Any
    fetched_at: str
    valid_at: str | None
    licence_status: str
    attribution: str | None
    fallback: bool = False
    stale: bool = False
    status: str = "AVAILABLE"
    note: str | None = None

    def as_dict(self) -> dict:
        return {
            "source": self.source, "variable": self.variable,
            "data_class": self.data_class, "data": self.data,
            "fetched_at": self.fetched_at, "valid_at": self.valid_at,
            "licence_status": self.licence_status,
            "attribution": self.attribution, "fallback": self.fallback,
            "freshness": "stale" if self.stale else "current",
            "status": self.status, "note": self.note,
        }


class WeatherProvider(Protocol):
    source_id: str
    licence_status: str

    async def current(self, **kwargs) -> ProviderResponse | None: ...
    async def forecast(self, **kwargs) -> ProviderResponse | None: ...
    async def historical(self, **kwargs) -> ProviderResponse | None: ...
    async def snow(self, **kwargs) -> ProviderResponse | None: ...


class BaseProvider:
    source_id = "base"
    licence_status = "BLOQUEADA"

    async def current(self, **kwargs):
        return None

    async def forecast(self, **kwargs):
        return None

    async def historical(self, **kwargs):
        return None

    async def snow(self, **kwargs):
        return None

    def unavailable(self, variable: str, data_class: str, reason: str):
        return ProviderResponse(
            source=self.source_id, variable=variable, data_class=data_class,
            data=None, fetched_at=_now(), valid_at=None,
            licence_status=self.licence_status, attribution=None,
            status="UNAVAILABLE", note=reason,
        )


class AemetProvider(BaseProvider):
    source_id = "aemet"
    licence_status = SOURCE_STATUS[source_id]

    async def current(self, **kwargs):
        from .aemet_station_observations import fetch_aemet_station_observations
        result = await fetch_aemet_station_observations()
        if result.get("status") != "AVAILABLE":
            return self.unavailable("meteorological_observation", "OBSERVATION", "AEMET station feed unavailable")
        return ProviderResponse(
            self.source_id, "meteorological_observation", "OBSERVATION",
            result, result.get("fetched_at") or _now(), result.get("valid_at"),
            self.licence_status, result.get("attribution") or "Fuente: AEMET",
        )

    async def forecast(self, **kwargs):
        from .aemet_mountain_forecast import fetch_aemet_mountain_forecast
        result = await fetch_aemet_mountain_forecast()
        if result.get("status") != "AVAILABLE":
            return self.unavailable("mountain_forecast", "REGIONAL_DAILY_FORECAST", "AEMET mountain bulletin unavailable")
        return ProviderResponse(
            self.source_id, "mountain_forecast", "REGIONAL_DAILY_FORECAST",
            result, result.get("fetched_at") or _now(), result.get("issued_at"),
            self.licence_status, result.get("attribution") or "Fuente: AEMET",
        )


class EcmwfProvider(BaseProvider):
    source_id = "ecmwf_open_data"
    licence_status = SOURCE_STATUS[source_id]

    async def forecast(self, **kwargs):
        from .ecmwf_open_data import fetch_ecmwf_open_data
        result = await fetch_ecmwf_open_data(
            float(kwargs["latitude"]), float(kwargs["longitude"]),
            probe_only=bool(kwargs.get("probe_only", False)),
        )
        if result.get("status") not in {"AVAILABLE", "VALIDATED"}:
            return self.unavailable("numerical_weather_forecast", "NWP_FORECAST", f"ECMWF status: {result.get('status', 'unknown')}")
        return ProviderResponse(
            self.source_id, "numerical_weather_forecast", "NWP_FORECAST",
            result, result.get("fetched_at_utc") or _now(),
            result.get("run_issued_at_utc"), self.licence_status,
            "ECMWF Open Data; CC BY 4.0; see SOURCES.md",
        )


class ReanalysisProvider(BaseProvider):
    """ERA5-Land/CERRA adapter boundary; no data is fabricated or downloaded here."""
    def __init__(self, source_id: str, dataset_url: str):
        self.source_id = source_id
        self.dataset_url = dataset_url
        self.licence_status = SOURCE_STATUS[source_id]

    async def historical(self, **kwargs):
        return self.unavailable(
            kwargs.get("variable", "historical_weather"),
            "REANALYSIS",
            "Dataset licence identified; dataset-specific acquisition/normalisation is not wired. " + self.dataset_url,
        )


class ClmsProvider(BaseProvider):
    source_id = "clms"
    licence_status = SOURCE_STATUS[source_id]

    async def snow(self, **kwargs):
        return self.unavailable(
            "satellite_snow_cover", "SATELLITE_DERIVED",
            "Commercial reuse is permitted by CLMS; product raster acquisition/QA is not wired into this provider boundary.",
        )


class ErhinProvider(BaseProvider):
    source_id = "erhin_field"
    licence_status = SOURCE_STATUS[source_id]

    async def snow(self, **kwargs):
        return self.unavailable(
            "snow_depth_density", "FIELD_CAMPAIGN",
            "Commercial reuse rights for the specific ERHIN field-series product are not established; blocked.",
        )

    async def historical(self, **kwargs):
        return await self.snow(**kwargs)


class CheSaihProvider(BaseProvider):
    source_id = "che_saih"
    licence_status = SOURCE_STATUS[source_id]

    async def current(self, **kwargs):
        return self.unavailable(
            "hydrological_series", "HYDROLOGICAL_OBSERVATION",
            "SAIH feed/export commercial redistribution terms are not established; blocked.",
        )

    async def historical(self, **kwargs):
        return await self.current(**kwargs)


class AramonProvider(BaseProvider):
    source_id = "aramon"
    licence_status = SOURCE_STATUS[source_id]

    async def current(self, **kwargs):
        return self.unavailable(
            "piste_lift_status", "OPERATOR_STATUS",
            "Link-only until written commercial reuse permission is obtained.",
        )

    async def snow(self, **kwargs):
        return await self.current(**kwargs)


class OpenMeteoFreeProvider(BaseProvider):
    source_id = "open_meteo_free"
    licence_status = SOURCE_STATUS[source_id]

    async def forecast(self, **kwargs):
        return self.unavailable(
            "weather_forecast", "NWP_FORECAST",
            "Excluded: Open-Meteo Free API terms restrict use to non-commercial purposes.",
        )


PROVIDERS: dict[str, WeatherProvider] = {
    "aemet": AemetProvider(),
    "ecmwf_open_data": EcmwfProvider(),
    "era5_land": ReanalysisProvider("era5_land", "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land"),
    "cerra": ReanalysisProvider("cerra", "https://cds.climate.copernicus.eu/datasets/reanalysis-cerra-single-levels"),
    "clms": ClmsProvider(),
    "erhin_field": ErhinProvider(),
    "che_saih": CheSaihProvider(),
    "aramon": AramonProvider(),
    "open_meteo_free": OpenMeteoFreeProvider(),
}

# Only like-for-like variables/classes may be chained. Reanalysis is never a
# live-observation fallback and satellite snow cover is not snow depth.
DEFAULT_PRIORITY = {
    "meteorological_observation": ("aemet",),
    "mountain_forecast": ("aemet", "ecmwf_open_data"),
    "numerical_weather_forecast": ("ecmwf_open_data",),
    "historical_weather": ("era5_land", "cerra"),
    "satellite_snow_cover": ("clms",),
    "snow_depth_density": ("erhin_field",),
    "hydrological_series": ("che_saih",),
    "piste_lift_status": ("aramon",),
}


async def resolve_data(
    variable: str, method: str, *, commercial: bool = True,
    priority: dict[str, tuple[str, ...]] | None = None, **kwargs,
) -> dict:
    """Try configured providers in order; fail closed and retain provenance."""
    if method not in {"current", "forecast", "historical", "snow"}:
        raise ValueError("unsupported_provider_method")
    order = (priority or DEFAULT_PRIORITY).get(variable, ())
    failures = []
    for index, source_id in enumerate(order):
        provider = PROVIDERS.get(source_id)
        if provider is None:
            failures.append({"source": source_id, "reason": "adapter_not_registered"})
            continue
        if commercial and provider.licence_status in COMMERCIAL_BLOCKED:
            failures.append({"source": source_id, "reason": "commercial_license_gate"})
            continue
        try:
            result = await getattr(provider, method)(variable=variable, **kwargs)
        except Exception as exc:
            failures.append({"source": source_id, "reason": type(exc).__name__})
            continue
        if result is None or result.data is None or result.status != "AVAILABLE":
            failures.append({"source": source_id, "reason": result.note if result else "no_data"})
            continue
        result.fallback = index > 0
        payload = result.as_dict()
        payload["provider_attempts"] = failures
        return payload
    return {
        "source": None, "variable": variable, "data_class": None,
        "data": None, "fetched_at": _now(), "valid_at": None,
        "licence_status": None, "attribution": None, "fallback": False,
        "freshness": "unavailable", "status": "UNAVAILABLE",
        "label": "no disponible", "provider_attempts": failures,
    }


async def provider_health(*, commercial: bool = True) -> dict:
    """Configuration health, not a claim that upstream feeds are live."""
    rows = []
    for source_id, provider in PROVIDERS.items():
        blocked = commercial and provider.licence_status in COMMERCIAL_BLOCKED
        rows.append({
            "source": source_id, "licence_status": provider.licence_status,
            "commercial_enabled": not blocked,
            "connector_status": "BLOCKED_BY_LICENSE" if blocked else "CONFIGURED_OR_DISCOVERY_ONLY",
            "checked_at": _now(),
        })
    return {"checked_at": _now(), "commercial_mode": commercial, "providers": rows}
