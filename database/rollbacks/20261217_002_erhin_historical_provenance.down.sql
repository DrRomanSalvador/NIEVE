-- Manual rollback for ephemeral/test databases only; never run in production without a backup.
DROP TABLE IF EXISTS erhin_observation;
DROP TABLE IF EXISTS erhin_acquisition_attempt;
DROP TABLE IF EXISTS erhin_source_artifact;
DELETE FROM schema_migrations WHERE version = '20261217_002_erhin_historical_provenance';
