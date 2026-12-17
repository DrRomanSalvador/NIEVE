# Aragón avalanche bulletin adapter

## Implemented

- Official publication system: Aragón's ALBINA bulletin platform, documented by the Gobierno de Aragón and the upstream ALBINA server.
- Public API base: `https://api.avalanche.report/albina/api`.
- Acquisition sequence: `GET /bulletins/latest` to obtain the published bulletin date, then `GET /bulletins/caaml?date={date}&regions=XA&lang=es` to retrieve the published CAAML XML for Aragón's parent region.
- The API route and region handling are taken from the public ALBINA server source; region `XA` is the Aragón region identifier in its deployment configuration.
- Read-only NIEVE endpoint: `GET /api/v1/avalanche/aragon`.
- Parser preserves the regional bulletin scope, validity interval, danger-rating values, avalanche-problem types, and original elevation/aspect/location references.
- Each parsed payload carries retrieval time and SHA-256 of the exact UTF-8 CAAML payload, plus the bulletin date and upstream HTTP statuses.
- Fetch, size, malformed XML, DTD/entity, and missing latest-date failures fail closed as `UNAVAILABLE`; empty valid XML returns `NO_USABLE_BULLETIN_CONTENT`.
- No values are synthesized. No regional danger rating is converted to piste-level risk, snow depth, SWE, or opening probability.

## Tests and live gate

- Unit tests cover CAAML namespace handling, danger ratings, avalanche problems, reference preservation, validity start/end, empty payloads, malformed XML, DTD/entity rejection, timezone-aware retrieval timestamps, and payload hashing.
- The GitHub Actions live probe now targets the public ALBINA API rather than the legacy static XML URLs, which returned HTTP 404 in the earlier probe.
- The live API probe is still pending. Do not mark the source operational until GitHub Actions confirms that the latest endpoint and CAAML publication both return usable data.

## Not yet implemented / activation gates

- CAAML elevation/aspect references are retained verbatim. Resolving human-readable labels requires parsing the matching CAAML definitions and validating them against the official schema.
- The endpoint is read-only and does not persist bulletin versions. Historical retention requires a persistence-owned migration and ingestion job.
- The public data page says data are freely available; product-specific commercial reuse and attribution terms still require review.
- This is regional expert context only, not a piste-specific avalanche assessment.

## AROME dependency

Météo-France's AROME API is account-gated. Do not configure or call it until an owner-provided credential is available and the selected API product, domain, GRIB schema, and target-point coverage have passed a live technical probe. No credentials are embedded in code or committed.
