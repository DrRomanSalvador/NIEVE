# Multimodel mountain-source integration matrix — 2026-12-17

## Purpose

This matrix adds official and specialist mountain sources to NIEVE's governed source registry. It is an acquisition and integration backlog, **not evidence that the new feeds have already been downloaded, persisted, calibrated or validated**.

## Priority order for the target resorts

1. **AEMET / Gobierno de Aragón avalanche bulletin** — highest-priority expert nivological context for the Aragonese Pyrenees. Preserve bulletin issue/validity, danger region, avalanche problem, aspect and elevation bands. The bulletin is regional and cannot be translated into piste-specific depth or a piste-level hazard score.
2. **AEMET mountain forecast and AEMET OpenData** — named Formigal-Sarrios (1800 m) and Panticosa-Petrosos (1850 m) station context; separate station observations, 24-hour snowfall reports and forecasts. A station's altitude does not imply that it represents every piste.
3. **ECMWF IFS 0.1° / IFS 0.25° / AIFS / ENS** — retain exact model, product, initialization, member, valid time, native grid, vertical level and lead time. IFS 0.1° and 0.25° are resolutions of the same model family, not independent models.
4. **DWD ICON Global / ICON-EU** — independent NWP family, with native-grid decoding and target-coordinate coverage checks. Do not select ICON-D2 for the Pyrenees unless its actual domain proves coverage.
5. **NOAA GFS / GEFS** — independent global NWP family and ensemble context. Its coarser 0.25° grid must remain visibly lower-resolution than regional products.
6. **Météo-France AROME** — high-resolution regional candidate for French Pyrenean coverage. Account/token required; only use target points actually covered by the requested product. AROME 1.3/2.5 km grid spacing is not proof of local skill.
7. **Météo-France BRA** — expert avalanche assessment for French massifs. Keep massif polygons and national-border scope; never transfer a French massif danger rating directly to the Spanish side.
8. **Meteocat mountain/Pirineu and peak forecasts** — includes named-peak forecasts with elevation-band fields in documented endpoints. Geographical scope is Catalan Pyrenees; it is not a direct Formigal/Panticosa feed.
9. **Aramón public snow report archive** — retain as operator-reported piste/lift state and sector-level snow information. Sector depth is not piste depth. Do not infer missing values.

## Vertical and spatial matching contract

Every weather forecast record must preserve:
- `source_id`, provider, model family, model/version, product, run initialization UTC, member/perturbation, valid UTC, lead time and retrieval UTC;
- latitude/longitude, native grid identifier, grid-cell coordinates, grid-cell elevation if available, native vertical coordinate/level and its units;
- variable short name, standard name where known, native units, normalized SI value, accumulation interval and statistical processing;
- source payload SHA-256, decoder/library version, QC status, licence/attribution and freshness.

Every target location must be derived from **verified station coordinates or authorized resort/piste geometry**. Attach official terrain elevation from the best available CNIG/IGEAR DEM only after CRS, horizontal datum, vertical datum, epoch, coverage and NoData checks. Until official piste geometry and elevations pass those gates, do not manufacture point coordinates or altitude bands.

Vertical products should be represented as distinct supports:
- measured station level (e.g. AEMET named station, SAIH telenivometer);
- model surface grid cell and model orography;
- pressure/model levels and geopotential-derived heights, retaining native coordinates;
- explicit expert forecast elevation bands (e.g. AEMET/avalanche bulletin or Meteocat named peaks);
- terrain-derived piste elevation bands only after official geometry/DEM validation.

No lapse-rate adjustment, vertical interpolation, downscaling or spatial interpolation may be described as measured data. Any such derived field must carry method/version, uncertainty and validation status.

## Multi-model design and quality control

- Do not merge models by averaging raw values before cycle alignment, unit harmonization, grid coverage and bias checks.
- Do not treat IFS, AIFS, IFS ENS members, or two resolutions of one model family as independent providers.
- Retain each model separately; calculate consensus/spread only after matched valid times and documented dependence groups.
- Compare forecasts against independent station observations at compatible height, time interval and variable. A forecast snow-depth field is not ground truth.
- Report source coverage by resort, altitude band, aspect, variable and lead time; missing coverage remains `AUSENTE`, not zero.
- For avalanche danger, preserve the official expert bulletin as a separate categorical regional product. It is not a meteorological ensemble member and must not be blended into snow-depth estimates.
- Commercial activation is blocked wherever credentials, provider terms, attribution or data redistribution rights are unresolved.

## Evidence references

- AEMET mountain forecasts and avalanche bulletins: https://www.aemet.es/es/eltiempo/prediccion/montana
- AEMET OpenData API: https://opendata.aemet.es/dist/
- Aragon avalanche bulletin portal: https://aludes.aragon.es/
- ECMWF Open Data, including IFS 0.1° and 0.25°: https://www.ecmwf.int/en/forecasts/datasets/open-data
- Météo-France AROME API: https://www.data.gouv.fr/dataservices/api-modele-arome
- Météo-France avalanche bulletin API: https://www.data.gouv.fr/dataservices/api-bulletin-avalanche
- DWD Open Data: https://opendata.dwd.de/weather/nwp/
- NOAA/NCEP GFS: https://www.nco.ncep.noaa.gov/pmb/products/gfs/
- NOAA/NCEP GEFS: https://www.nco.ncep.noaa.gov/pmb/products/gens/
- Meteocat mountain/peak forecast API: https://apidocs.meteocat.gencat.cat/documentacio/prediccio/

## Explicitly not completed by this change

This change does not add provider credentials, fetch or persist new forecast payloads, apply database migrations, enable a new production model, or claim skill improvement. Those require live acquisition probes, source-specific parsing/GRIB QA, storage schema, target-domain coverage checks, and independent matched-observation backtests.
