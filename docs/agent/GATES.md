# Release gates — RC1 v11

## B2 — mandatory merge gate

A pull request may be merged only when every condition below is verified against its exact head SHA:

1. The complete PR diff has been reviewed, including generated files, workflow changes, dependencies, and documentation.
2. No new or expanded unguarded initialization is introduced. Inspect all occurrences and call paths for `_initialize_locked`, `init.sql`, DDL and DML. Any initialization path must be guarded and its behavior covered by tests.
3. Every required CI job is green in a workflow run triggered by `pull_request` for the exact current head SHA. No pending, failed, cancelled, skipped-required, or divergent-head run may be substituted.
4. No protected files are changed: `backend/app/engine.py`, `backend/app/snow_observations.py`, `backend/app/catalog.py`, canonical SHA-256 implementation, risk thresholds, and protected geospatial layers.
5. GitHub reports the PR as mergeable.

B2 evidence is recorded in the RC1 ledger with the PR number, exact head SHA, diff review, initialization scan output, protected-file check, and run ID/job conclusions.

## Production access boundary

Production is read-only and restricted to:
- `GET /ready`
- `GET /health`
- `GET /api/health`
- Downloading static HTML and static assets without executing JavaScript.

Never call prediction or alert endpoints in production: they write snapshots. No production writes, synthetic traffic, Railway configuration changes, deployment triggers, or secret disclosure.

## Evidence labels

- `VERIFICADO`: directly confirmed in this session with SHA, run/job, command output, or response.
- `MODELADO`: implementation rule, simulation, or unvalidated model output.
- `AUSENTE-NO VERIFICADO`: missing, unavailable, or not checked.

A historical handoff is not current verification.

## Release status

`SELLABLE_TODAY` requires all T1–T11 evidence. Otherwise use `SELLABLE_PENDING_OWNER` only when the remaining blocker genuinely requires owner credentials, a protected-file change, legal/commercial decision, or station data. All other failures must be fixed or explicitly excluded under the release scope rule.
