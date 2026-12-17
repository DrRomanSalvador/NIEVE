# Aragón avalanche bulletin adapter

## Implemented

- Public source: `https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml`.
- Format: CAAML XML, served by the Aragón Avalanche Bulletin open-data portal.
- Read-only endpoint: `GET /api/v1/avalanche/aragon`.
- Parser preserves the regional bulletin scope, validity interval, danger-rating values, avalanche-problem types, and the original elevation/aspect/location references.
- Each parsed payload carries retrieval time and SHA-256 of the exact UTF-8 XML payload.
- Fetch, size, malformed XML, and DTD/entity failures fail closed as `UNAVAILABLE`; empty valid XML returns `NO_USABLE_BULLETIN_CONTENT`.
- No values are synthesized. No regional danger rating is converted to piste-level risk, snow depth, SWE, or opening probability.

## Tests

`backend/tests/test_aragon_avalanche.py` covers CAAML namespace handling, danger ratings, avalanche problems, reference preservation, empty payloads, malformed XML, DTD/entity rejection, timezone-aware retrieval timestamps, and payload hashing.

## Not yet implemented / activation gates

- A live source fetch and validation against a captured official bulletin have not yet been run in CI or production.
- CAAML elevation/aspect references are retained verbatim. Resolving their human-readable labels requires parsing the matching CAAML definitions and validating them against the official schema.
- The endpoint is read-only and does not persist bulletin versions. Historical retention requires a persistence-owned migration and ingestion job.
- The public data page says data are freely available; product-specific commercial reuse and attribution terms still require review.
- This is regional expert context only, not a piste-specific avalanche assessment.

## AROME dependency

Météo-France's AROME API is account-gated. Do not configure or call it until an owner-provided credential is available and the selected API product, domain, GRIB schema, and target-point coverage have passed a live technical probe. No credentials are embedded in code or committed.
