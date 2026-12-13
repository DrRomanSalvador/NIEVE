# ADR-0001: Canonical persistence readiness contract

- Status: Accepted for implementation in S3; deployment pending authorization.
- Date: 2026-12-13.

## Context

The health payload combined process-local initialization flags (_SCHEMA_READY, _STATE) from persistence_status() with the independently probed database state from persistence_readiness(). The health handler overwrote state and mode with the probe result but originally left schema_ready from the process-local flag. This produced state=ready with schema_ready=false. Commit 964253d0b695bb4cb370a41271006b600f02985f added the missing override for schema_ready; S3 makes the entire readiness tuple derive from one probe.

## Decision

persistence_readiness() is the sole source for state, mode, schema_ready, missing_tables, postgis_version and auto_init. The closed state vocabulary is not_checked, ready, no_postgis_available, postgis_not_enabled, schema_missing and connection_error. mode=waiting_for_postgis is permitted only when state=not_checked. Readiness probes use a read-only transaction, bounded connection and statement timeouts, and a 15-second cache. No connection string is included in API responses.

The enabled, last_error and memory_observation_count fields are retained for compatibility and marked deprecated in OpenAPI. No response field is removed by this ADR.

## Consequences

Consumers must use state and schema_ready from the canonical readiness object. /ready returns HTTP 200 only for ready; every other state returns HTTP 503. Production deployment verification remains a separate release gate and requires an authorized deployment.
