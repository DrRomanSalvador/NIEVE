# NIEVE — one-page pilot brief for Aramón

## Purpose
NIEVE is a pre-pilot data integration and snow-information platform for Formigal and Panticosa. It aims to consolidate meteorological observations, numerical forecasts, satellite snow-cover products and historical context with explicit provenance, freshness and quality labels.

## Current evidence
- Deployed software identified at commit `280ce776`.
- AEMET station and mountain-source adapters are present in the repository; production ingestion and measured latency are not yet demonstrated.
- ECMWF Open Data permits commercial use for the applicable open subset under CC BY 4.0; production persistence remains incomplete.
- Copernicus CLMS permits commercial use with attribution; the specific raster download/QA pipeline is not yet demonstrated.
- Predictor validation on independent local snow-depth data is not available.

## Pilot proposal
8 weeks, 9.500–12.500 € + IVA if applicable, subject to written scope, source rights, access to data and acceptance criteria. Deliverables: source register, two-resort panel, traceable CSV/PDF, source-health view, and validation report or explicit non-evaluability report.

## Data rights
Aramón reports, piste/lift status, maps and webcams are not ingested, copied or redistributed without written permission. Until then, the interface may link to official pages only. No Aramón data is represented as NIEVE-owned data.

## Boundaries
NIEVE is not an official opening system, safety system, avalanche warning system or substitute for operational decisions. No accuracy, availability, latency, coverage or financial savings are guaranteed.

## Next technical gate
Written permission and a sample historical dataset with timestamps, units, QC, spatial identifiers and explicit validation/commercial-use rights. Without that dataset, predictor validation remains blocked.
