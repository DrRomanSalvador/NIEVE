# Scientific source architecture and predictive validation protocol

Status: engineering specification. Execution order, verified integration states and machine-enforced validation gates are maintained in [SCIENCE_EXECUTION_PLAN.md](SCIENCE_EXECUTION_PLAN.md) and [SCIENCE_VALIDATION_PLAN.json](../data/SCIENCE_VALIDATION_PLAN.json). This document does not claim that any model described here is implemented, operational, or validated.

## 1. Scientific objective and separation of prediction tasks

NIEVE must not collapse distinct targets into one generic "snow risk" score. Maintain separate, versioned products:

1. **Mountain weather**: probabilistic precipitation phase, snowfall water equivalent (SWE increment), snow level, wind/gusts, temperature, humidity, radiation and rain-on-snow, at lead times 0–6 h, 6–24 h, 24–72 h, 3–10 d and subseasonal outlook where skill exists.
2. **Snowpack state**: snow depth, SWE, density, temperature profile, liquid water content, grain type/size, crusts, weak layers, settlement, albedo and surface energy balance. Separate assimilated/observed state from simulated state.
3. **Avalanche activity and danger**: regional danger and avalanche problem types, then probabilistic activity/instability support by elevation band, aspect and terrain unit. Never convert a regional danger level into a piste- or slope-specific safety guarantee.
4. **Resort operations**: probability of piste/sector opening, wind-related lift restrictions, snowmaking windows and operational disruption. This is not an avalanche-safety product.
5. **Extreme circulation**: probabilities of circulation regimes and extreme snowfall at regional scales, with explicit lead time and calibrated uncertainty. A stratospheric signal is a predictor candidate, not an event forecast by itself.

Every value must carry source, model/product/version, run issue time, retrieval time, valid time, location/geometry, vertical level, units, spatial/temporal support, quality flags, licence/attribution, and whether it is observed, analysed, reanalysed, forecast, derived or inferred.

## 2. Source families to integrate and evaluate

A source is not "integrated" merely because it appears in the catalogue. It advances through discovered -> access tested -> schema/units validated -> persisted -> quality controlled -> aligned to target -> backtested -> production eligible. Keep unavailable sources visible with an explicit reason; never fabricate a value to fill a gap.

### A. In-situ weather, snow and avalanche observations (highest priority for local truth)

- AEMET OpenData: automatic weather stations, mountain stations, precipitation, temperature, wind, humidity, snow-depth and snow-level observations where actually available; historical station series and quality flags. Confirm station metadata, relocation, exposure, sensor changes and missingness.
- AEMET radar mosaics and precipitation products: radar-derived precipitation and nowcasting where accessible; account for beam blockage, bright band, orographic undercatch and solid-precipitation bias.
- AEMET mountain forecasts, Meteoalerta CAP/Atom warnings and regional avalanche bulletins.
- Aragón SAIH / CHE Ebro: hydrometeorological stations, precipitation, discharge, snow gauges/telenivometers and archived series. Validate station identity and measurement semantics before use.
- ERHIN / MITECO / CHE: snow-course campaigns, snow depth, SWE, snow water resource, telenivometer observations, basin reports, historical campaign and GIS metadata.
- Aragón Avalanche Bulletin / Civil Protection, AEMET BPA, ICGC avalanche bulletins, Météo-France BRA and Andorra avalanche services: danger level, avalanche problems, elevation/aspect distribution, expected size, validity, confidence, recent activity and bulletin version. Parse structured CAAML/XML where offered; otherwise retain the original PDF, checksum and reviewed extraction.
- Field observations and incident records: avalanche occurrence, date/time interval, coordinates or mapped polygon, size, trigger, type, aspect/elevation, destructive potential, observation confidence, source and duplicate linkage. Seek authorised records from avalanche services, rescue agencies, ski areas and published databases. Absence of a report is not a confirmed absence of avalanche activity.
- Resort-operated weather/snow/avalanche-control observations, piste status and closure/opening logs, lift wind sensors and snowmaking logs, only under an appropriate data agreement. Keep these operational records distinct from public forecasts.

### B. Numerical weather prediction and ensemble forecasts

- ECMWF IFS deterministic and ENS, AIFS deterministic and ensemble where available; retain complete cycles, members, pressure/single levels and native grid metadata.
- NOAA/NCEP GFS and GEFS; retain ensemble member identity and complete-cycle/member coverage.
- DWD ICON global and ICON-EU; verify actual target-grid coverage and vertical levels.
- Météo-France AROME and ARPEGE / PEARP where access and terms permit; particularly valuable high-resolution mountain forcing, but do not assume API availability.
- AEMET HARMONIE-AROME products where an authorised feed exists.
- MET Norway Locationforecast as a point-forecast comparator, not a substitute for mountain observations or high-resolution terrain modelling.
- Meteocat mountain forecasts for Catalonia only where geographically relevant; do not use as a direct forecast for Formigal/Panticosa.
- Use forecast archives and reforecasts/hindcasts (ECMWF, NOAA and other providers where available) to reconstruct what was knowable at each historical issue time. Current reanalysis is not a valid replacement for archived forecast runs in a real-time forecast skill test.

For every NWP source, test native resolution, elevation, grid-cell distance, orographic representativeness, run completeness, member completeness, cycle latency, variable/level mapping, accumulation windows, precipitation phase and licence. Avoid treating correlated models as independent votes.

### C. Reanalysis, climate and circulation diagnostics

- ERA5 and ERA5-Land: long historical baseline, surface and pressure-level meteorology, snow variables and circulation diagnostics; use their resolution limitations explicitly.
- CERRA: European high-resolution regional reanalysis, including mountain-relevant fields; evaluate coverage, variables and temporal span.
- Météo-France S2M (SAFRAN–Crocus–MEPRA lineage): a key Pyrenees reference for meteorological forcing, layered snowpack and avalanche diagnostics, subject to geographic coverage, access and licence. It is not a substitute for local Spanish-side validation.
- Crocus–ERA5 daily snow product: snow depth, SWE, liquid water content, albedo, surface/internal temperature and snow-cover fraction; use as a model/reanalysis comparator, not as ground truth.
- E-OBS and station climatologies for broad-scale temperature/precipitation context, not fine-scale slope truth.
- For stratosphere/troposphere coupling derive from ERA5 and operational ensembles: 10/50/100 hPa geopotential and temperature, zonal-mean zonal wind at 60°N and 10 hPa, polar-cap geopotential anomalies, vortex centroid/elongation/split metrics, wave-1/wave-2 heat flux and EP-flux diagnostics, NAM/AO, NAO, blocking, jet latitude/strength, Rossby-wave breaking, Atlantic ridge position and persistence.
- Evaluate QBO, MJO, ENSO and other teleconnections only as candidate predictors with out-of-sample incremental skill. They are not deterministic local snowfall signals.

### D. Snow-cover remote sensing and terrain

- Copernicus Sentinel-2 L2A (NDSI/snow-cover fraction, cloud/snow discrimination, terrain shadow and acquisition time); Sentinel-1 SAR for cloud-independent complementary snow/wetness signals where scientifically suitable.
- MODIS/Terra-Aqua and VIIRS snow-cover products for daily broad-area temporal continuity, with resolution and cloud gaps recorded.
- Copernicus CLMS High Resolution Snow and Ice products, including Fractional Snow Cover where available.
- Landsat archive for historical snow-cover reconstruction at lower temporal frequency.
- DEM: CNIG/IGN MDT05/MDT25 and ICEARAGON/IGEAR elevation products. Derive slope, aspect, curvature, roughness, terrain position, elevation bands, ridges, gullies, avalanche paths and potential runout zones. Record DEM version, CRS, resolution and vertical datum.
- Official piste/sector geometry and lift infrastructure from the operator or permitted authoritative sources. OpenStreetMap may support orientation/QA but must not be presented as authoritative piste geometry.
- Satellite snow cover is not snow depth or SWE. Cloud, canopy, shadow and mixed pixels must be quality masked; satellite products should constrain spatial coverage, not invent snowpack stratigraphy.

### E. Historical and event datasets

- Historical snowfall and extreme precipitation events from AEMET, E-OBS, ERA5/CERRA and station archives; compile event definitions by region, elevation and duration.
- Pyrenean avalanche inventories, event chronologies, published geomorphological and dendrochronological records, and available accident/incident reports. Preserve uncertainty and inventory completeness.
- Published upper Gállego station datasets and other peer-reviewed Pyrenees datasets; verify DOI, actual files, variables, station metadata and licence before ingestion.
- Historical ski-area snow reports, piste openings and closures, only where timestamps and source provenance are available. These are operational outcomes, not direct observations of snowpack safety.
- Filomena (January 2021) and other Iberian extreme snowfall episodes should be separate case studies, not the only training examples. Include near-misses and non-events to reduce selection bias.

## 3. Modelling architecture

### Mountain weather and snowfall
Use multi-model ensemble predictors with terrain-aware post-processing. Predict precipitation phase from wet-bulb temperature/profile and microphysics-relevant fields, not a fixed 0 °C surface threshold. Estimate snowfall water equivalent first; convert to depth only with an explicit, uncertain snow-density model. Correct solid precipitation undercatch when validating gauges, with station/exposure-specific uncertainty. The Filomena literature reports substantial solid-precipitation undercatch, so uncorrected gauge totals can mis-score a forecast.

### Snowpack
Drive a physically based multilayer model such as Crocus or SNOWPACK with bias-corrected meteorological forcing. If operationally feasible, run multiple aspects/elevation bands and terrain classes rather than one resort-centre column. Assimilate only observations with known support and uncertainty. Compare snow depth, SWE and snow-cover fraction separately. Track weak-layer formation/persistence, crusts, wind slabs, wetting and refreezing; do not infer a weak layer solely from a weather proxy.

### Avalanche support
Use a transparent hybrid: physically simulated snowpack features + recent weather loading + observed avalanche activity + regional bulletin/problem labels + terrain exposure. Separate dry-snow, wind-slab, persistent-weak-layer, wet-snow and glide problems. The output should be a calibrated probability or ordinal distribution for a clearly defined target and region/time window, not a fabricated precise slope danger score. Include a human-review/stop condition when key observations are absent or conditions change rapidly.

### Polar vortex and extreme events
Build a separate subseasonal regime model. Predict circulation regime probabilities and regional extreme-precipitation/snowfall exceedance probabilities, not "polar vortex collapse -> Filomena". Test whether stratospheric features add out-of-sample skill beyond tropospheric predictors and ensemble forecasts. Track forecast lead and regime transition uncertainty.

### Resort operations
A distinct model estimates sector opening, lift wind restrictions and snowmaking windows from weather, snow depth/quality, terrain, lift exposure and observed operational decisions. Never use resort opening as a proxy for avalanche safety.

## 4. Statistical validation requirements

1. **Define targets before training.** Examples: 24 h new-snow SWE at a station; 48 h snow-depth change; avalanche occurrence in a mapped region and time window; bulletin danger category by massif/elevation band; snowfall exceedance over a defined threshold; sector opening outcome.
2. **Build a time-indexed immutable archive.** Save every forecast as issued, with issue/retrieval/valid times. Never train/evaluate using data that became available after the forecast issue time.
3. **Use chronological blocked validation and rolling-origin hindcasts.** No random row splits across adjacent times or stations. Keep entire storms/seasons and, where possible, spatial groups out of training. Report independent winters and event counts.
4. **Baselines:** persistence, climatology, simple lapse-rate/degree-day or precipitation-phase baseline, single best NWP model, and existing official forecast. A complex model must beat these baselines on held-out periods.
5. **Probabilistic metrics:** Brier score and Brier skill score, reliability diagrams, ROC-AUC/PR-AUC (with prevalence), log score, CRPS/CRPSS for continuous ensembles, rank histograms, PIT, spread-skill and coverage of prediction intervals.
6. **Categorical/ordinal metrics:** confusion matrix, macro-F1, balanced accuracy, Heidke/Gerrity skill where appropriate, weighted kappa and per-class recall. Never rely on overall accuracy for rare avalanches.
7. **Continuous metrics:** MAE, RMSE, bias, correlation, quantile loss and event-threshold scores. Stratify by lead time, elevation, aspect, precipitation regime and event severity.
8. **Rare events:** use precision-recall and event-based detection with false-alarm ratio, probability of detection, critical success index and lead time. Report confidence intervals and sample counts; no inflated skill from treating many adjacent grid cells as independent events.
9. **Calibration:** fit calibration only on training/validation folds, then freeze for test. Evaluate calibration drift by season and region. Report uncertainty intervals, not only point estimates.
10. **Ablation and added value:** compare weather-only, weather+terrain, +snowpack, +remote sensing, +avalanche observations, +stratospheric predictors. The extra source family is retained as predictive input only if it improves held-out skill or adds demonstrable operational value.
11. **Event studies:** reconstruct Filomena and other extremes with forecast runs available at each historical lead. For Astún, use only verified incident facts and contemporaneous forecasts/bulletins/observations; do not reverse-engineer a claimed successful prediction from post-event data.
12. **Data leakage audit:** no future observations, revised bulletins, post-event reports, current reanalysis substituted as forecast, or duplicate station/event records may enter predictors.
13. **Independent scientific review:** document assumptions, data lineage, limitations, model cards, reproducible evaluation scripts and versioned results.

## 5. Safety and claim policy

- NIEVE is a decision-support prototype, not an avalanche warning service or a substitute for official bulletins, local forecasters, field observations or rescue authorities.
- Never label a slope/piste "safe" from a model probability.
- If avalanche observations, snowpack state or forecast freshness are inadequate, return "insufficient evidence" and suppress a confident risk estimate.
- Keep observed, analysed, reanalysed, modelled and inferred values visibly separate.
- A source with no licence clearance, missing data or failed quality control remains visible as blocked/degraded, not silently discarded and not promoted to production.
- No performance claim until a reproducible out-of-sample test has passed predeclared thresholds against baselines.

## 6. Implementation order

P0: immutable forecast/observation store, complete source provenance, time alignment, data-quality/freshness monitoring, DEM and authoritative geometry, historical archive acquisition.

P1: AEMET/CHE/ERHIN observations and official avalanche bulletin ingestion; ECMWF/GEFS/ICON/AROME forecast adapters; S2M/Crocus and snow-cover satellite products where accessible.

P2: snowpack state estimation and independent station/satellite validation; terrain-stratified snow and wind-loading diagnostics.

P3: avalanche-event inventory and probabilistic support model; blocked temporal/spatial validation and human-review safeguards.

P4: stratosphere/troposphere regime archive and subseasonal ensemble evaluation; Filomena and other extreme-event hindcasts.

P5: resort operations model, piste/sector probability outputs and dashboard with explicit provenance and confidence.

Each stage must have tests, documented data rights, sample counts, coverage reports and acceptance criteria. No stage is considered complete merely because an adapter returns HTTP 200.


## Implemented technical probe: NOAA GFS stratosphere

The current prototype includes an isolated NOAA/NCEP GFS 0.25-degree global pressure-level adapter for 10 hPa. It requests UGRD, TMP and HGT at daily forecast leads from 24 to 360 hours through the NOMADS primary GFS 0.25-degree GRIB filter. The request is narrowed to the 59.875°N–60.125°N band while retaining the complete 0°–359.75° longitude circle. The decoder uses ecCodes array accessors to extract the 60°N zonal diagnostics; persistence remains unverified until a live decoded bundle is stored:
- zonal-mean zonal wind at 60°N / 10 hPa;
- zonal-mean temperature at 60°N / 10 hPa;
- wave-1 and wave-2 geopotential-height amplitudes at 60°N / 10 hPa.

The easterly-wind label is a forecast signal only. It is not a confirmed major sudden stratospheric warming. Wave amplitudes are raw diagnostics, not anomalies or calibrated event probabilities. A climatological reference, multi-level vortex geometry, and out-of-sample event verification remain necessary before classifying vortex displacement/split or estimating regional snowfall consequences.

The adapter is gated by `GFS_STRATOSPHERE_ENABLED`, persists immutable decoded forecast values with cycle, lead, valid time, source URL and SHA-256 metadata, and reports DEGRADED until raw GRIB retention and product-terms review are resolved. It must not be used as a substitute for regional tropospheric ensemble snowfall forecasts or local snowpack observations.
