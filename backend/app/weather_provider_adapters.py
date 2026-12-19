"""Adapters around existing source modules; preserve source-native semantics."""
from __future__ import annotations
from datetime import datetime, timezone
from .weather_provider import ProviderResult

def _now():
    return datetime.now(timezone.utc).isoformat()

class _Adapter:
    provider_id = "UNCONFIGURED"
    licence_status = "BLOQUEADA"
    commercial_enabled = False
    async def _unavailable(self, method):
        raise RuntimeError(f"{self.provider_id}_{method}_not_implemented_or_not_authorized")
    async def current(self, **kwargs): return await self._unavailable("current")
    async def forecast(self, **kwargs): return await self._unavailable("forecast")
    async def historical(self, **kwargs): return await self._unavailable("historical")
    async def snow(self, **kwargs): return await self._unavailable("snow")
    async def health(self): return {"provider": self.provider_id, "status": "NOT_PROBED", "licence_status": self.licence_status}

class AemetAdapter(_Adapter):
    provider_id = "AEMET_OPEN_DATA"
    licence_status = "SOLO_ATRIBUCION"
    commercial_enabled = True

    async def current(self, **kwargs):
        from .aemet_live import fetch_aemet_live_observations
        p = await fetch_aemet_live_observations(
            kwargs.get("station_id"), force_refresh=kwargs.get("force_refresh", False)
        )
        if p.get("status") != "AVAILABLE" or not p.get("observations"):
            raise RuntimeError("aemet_station_observations_unavailable")
        return ProviderResult(self.provider_id, "meteorological_station_observations",
            "station_observation", p, p.get("retrieved_at") or _now(), None,
            self.licence_status, "Fuente: Agencia Estatal de Meteorología (AEMET).")

    async def forecast(self, **kwargs):
        from .aemet_live import fetch_aemet_municipal_forecast
        municipality_id = kwargs.get("municipality_id")
        if not municipality_id:
            raise ValueError("aemet_municipality_id_required")
        p = await fetch_aemet_municipal_forecast(
            municipality_id, hourly=bool(kwargs.get("hourly", False)),
            force_refresh=kwargs.get("force_refresh", False)
        )
        if p.get("status") != "AVAILABLE":
            raise RuntimeError("aemet_municipal_forecast_unavailable")
        return ProviderResult(self.provider_id, "municipal_weather_forecast",
            "official_forecast", p.get("data"), p.get("retrieved_at") or _now(),
            None, self.licence_status, "Fuente: Agencia Estatal de Meteorología (AEMET).")

    async def snow(self, **kwargs):
        from .aemet_live import fetch_aemet_nivological_forecast
        area = kwargs.get("area")
        if not area:
            raise ValueError("aemet_nivological_area_required")
        p = await fetch_aemet_nivological_forecast(
            area, force_refresh=kwargs.get("force_refresh", False)
        )
        if p.get("status") != "AVAILABLE":
            raise RuntimeError("aemet_nivological_forecast_unavailable")
        return ProviderResult(self.provider_id, "official_nivological_forecast",
            "nivological_forecast", p.get("data"), p.get("retrieved_at") or _now(),
            None, self.licence_status, "Fuente: Agencia Estatal de Meteorología (AEMET).")

class ClmsAdapter(_Adapter):
    provider_id = "COPERNICUS_CLMS"
    licence_status = "OK_COMERCIAL"
    commercial_enabled = True
    async def snow(self, **kwargs):
        from .clms_hr_wsi import search_clms_hr_wsi_catalogue
        p = await search_clms_hr_wsi_catalogue(**kwargs)
        if p.get("status") != "AVAILABLE": raise RuntimeError("clms_catalogue_no_products")
        return ProviderResult(self.provider_id, "snow_product_catalogue", "catalogue_metadata", p,
            p.get("retrieved_at_utc") or _now(), None, self.licence_status,
            "Generated using European Union's Copernicus Land Monitoring Service information; add dataset DOI.")

class ErhinAdapter(_Adapter):
    provider_id = "MITECO_ERHIN"
    licence_status = "BLOQUEADA"
    async def snow(self, **kwargs):
        from .miteco_erhin_gis import fetch_miteco_erhin_gis_inventory
        p = await fetch_miteco_erhin_gis_inventory(force_refresh=kwargs.get("force_refresh", False))
        if p.get("status") not in {"AVAILABLE", "PARTIAL"}: raise RuntimeError("erhin_inventory_unavailable")
        return ProviderResult(self.provider_id, "snow_station_inventory", "inventory", p,
            p.get("retrieved_at_utc") or _now(), None, self.licence_status, "MITECO / ERHIN; dataset licence pending")

class CheSaihAdapter(_Adapter):
    provider_id = "CHE_SAIH"
    licence_status = "BLOQUEADA"
    async def snow(self, **kwargs):
        from .saih_telenivometers import fetch_saih_telenivometers
        p = await fetch_saih_telenivometers(force_refresh=kwargs.get("force_refresh", False))
        stations = p.get("stations") or []
        if not any(s.get("status") == "AVAILABLE" and s.get("observations") for s in stations):
            raise RuntimeError("saih_observations_unavailable")
        return ProviderResult(self.provider_id, "snow_station_observation", "station_observation", p,
            p.get("fetched_at") or _now(), None, self.licence_status, "CHEbro; reuse terms pending")

class AramonLinkAdapter(_Adapter):
    provider_id = "ARAMON_LINK_ONLY"
    licence_status = "BLOQUEADA"
    async def current(self, **kwargs):
        raise RuntimeError("aramon_link_only_no_commercial_extraction")

class OpenMeteoPaidAdapter(_Adapter):
    provider_id = "OPEN_METEO_PAID"
    licence_status = "OK_COMERCIAL"
    commercial_enabled = True
    async def forecast(self, **kwargs):
        import os
        from . import weather
        key = os.getenv("OPEN_METEO_API_KEY", "").strip()
        endpoint = os.getenv("OPEN_METEO_BASE_URL", "").strip()
        if not key or not endpoint.startswith("https://customer-api.open-meteo.com/"):
            raise RuntimeError("open_meteo_paid_subscription_not_configured")
        p = await weather._forecast_bundle_raw(kwargs["latitude"], kwargs["longitude"], "open_meteo")
        m = p.get("metadata") or {}
        return ProviderResult(self.provider_id, "weather_forecast", "forecast", p.get("data"),
            m.get("fetched_at") or _now(), None, self.licence_status, "Weather data by Open-Meteo.com",
            stale=m.get("stale", False))

class OpenMeteoFreeAdapter(_Adapter):
    provider_id = "OPEN_METEO_FREE"
    licence_status = "BLOQUEADA"
    async def forecast(self, **kwargs):
        raise RuntimeError("open_meteo_free_excluded_from_commercial_runtime")


class AifsOpenDataAdapter(_Adapter):
    """ECMWF AIFS Single 0.25-degree nearest-node forecast; no time interpolation."""
    provider_id = "ECMWF_AIFS_SINGLE"
    licence_status = "OK_COMERCIAL"
    commercial_enabled = True

    async def forecast(self, **kwargs):
        from .ecmwf_open_data import fetch_ecmwf_open_data
        from .aifs_series import normalize_aifs_rows
        latitude, longitude = kwargs.get("latitude"), kwargs.get("longitude")
        if latitude is None or longitude is None:
            raise ValueError("aifs_coordinates_required")
        bundle = await fetch_ecmwf_open_data(
            float(latitude), float(longitude),
            raw_archive_dir=kwargs.get("raw_archive_dir"),
            raw_archive_s3=kwargs.get("raw_archive_s3"),
        )
        if bundle.get("status") != "AVAILABLE":
            raise RuntimeError("ecmwf_open_data_bundle_unavailable")
        run = next((item for item in bundle.get("runs", []) if item.get("model_id") == "aifs-single"), None)
        if run is None:
            raise RuntimeError("aifs_single_product_missing")
        rows = normalize_aifs_rows(run)
        return ProviderResult(
            self.provider_id, "multi_variable_meteorological_forecast", "forecast",
            {"rows": rows, "run_issued_at_utc": bundle.get("run_issued_at_utc"),
             "coordinates": bundle.get("coordinates"), "grid_resolution_degrees": bundle.get("grid_resolution_degrees"),
             "attribution": bundle.get("attribution"), "license_status": bundle.get("license_status")},
            bundle.get("retrieved_at_utc") or _now(), rows[0]["valid_time"] if rows else None,
            self.licence_status, bundle.get("attribution"),
        )
