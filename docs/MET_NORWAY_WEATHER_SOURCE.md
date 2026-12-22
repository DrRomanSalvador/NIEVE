# MET Norway Locationforecast — source contract

## Role in NIEVE

NIEVE exposes MET Norway Locationforecast 2.0 as an independent forecast-context panel for Formigal and Panticosa. It is **not** used as input to the experimental snowpack engine, does not create piste-level snow estimates, and does not issue avalanche or opening decisions.

Endpoint: `GET /api/v1/weather/met-norway?resort=formigal|panticosa`

## Rights and identification

- MET Norway's official FAQ states that the data may be used commercially under CC BY 4.0.
- Attribution shown in the application: **Data from MET Norway (CC BY 4.0)**.
- The API requires an identifying `User-Agent` with application/version and a valid contact. The configured default points to this repository's enabled issue tracker, avoiding publication of a personal email address. It is declared in `.env.example` and can be overridden with `MET_NORWAY_USER_AGENT`.
- Data are also described under the Norwegian Licence for Open Government Data (NLOD) 2.0 unless a product states otherwise.

Official references:
- Terms of Service: https://docs.api.met.no/doc/TermsOfService
- FAQ: https://docs.api.met.no/doc/FAQ
- Locationforecast FAQ: https://docs.api.met.no/doc/locationforecast/FAQ
- Locationforecast data model: https://docs.api.met.no/doc/locationforecast/datamodel
- Licensing and Data Policy: https://docs.api.met.no/doc/License

## Refresh and cache contract

- Outside the Nordic region, Locationforecast is updated approximately every six hours.
- The product FAQ requires at least three hours between identical requests outside the Nordic region.
- NIEVE caches each resort coordinate for at least 10,800 seconds and extends that interval when the provider's `Expires` header requires it.
- The frontend requests the feed on initial load, station change, manual refresh and a three-hour timer. The current cache is process-local and is not persisted to PostgreSQL; no historical MET Norway archive is created.
- The repository Dockerfile starts one Uvicorn worker by default; multi-worker or multi-replica deployments are not supported for this adapter until a shared cache is added. A process restart resets the cache.
- After cache expiry, NIEVE sends `If-Modified-Since` when a `Last-Modified` value is available.
- Source update time and local retrieval time are separate fields. Missing or stale source timestamps produce a degraded status.
- A failed refresh may return a cached response only while it remains within the local 18-hour stale window; it is marked `DEGRADED`. Older data are not presented as current.

## Data semantics and limitations

- Coordinates are rounded to four decimals as required by the provider.
- No resort altitude is supplied because a verified elevation for the exact forecast point is not configured. MET Norway's default global topography adjustment is retained.
- The returned provider grid point is checked against the requested resort coordinate and exposed with its model-cell altitude, if supplied. That altitude is not a piste elevation. Formigal and Panticosa may map to the same grid cell; separate resort requests do not imply independent spatial resolution.
- The global forecast is based on ECMWF data with an approximately 9 km grid. The provider warns that complex terrain can be poorly resolved outside its Nordic priority area.
- The feed contains irregular forecast intervals. NIEVE preserves the original 1 h / 6 h / 12 h intervals and does not interpolate missing hours.
- Precipitation is an amount over the stated interval. NIEVE does not relabel it as hourly precipitation or snowfall depth.
- The feed does not provide a verified piste-level snow-depth observation or a local avalanche danger rating.
- Missing fields remain null. No synthetic fallback is generated.
- This source is supplementary context, not a validated operational safety forecast. It is deliberately excluded from the experimental snowpack engine until independent validation and backtesting support that use.
