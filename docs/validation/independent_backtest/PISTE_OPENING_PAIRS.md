# Piste-opening paired dataset

This layer is separate from numeric snow-depth/SWE NWP verification.

Aramon publishes dated daily snow reports under:
https://partesnieve.aramon.com/Ficheros/ARAMON-FORMIGAL/Historico/

An indexed original report dated 2015-12-26 contains piste-level tables and defines
A=open, C=closed, PA=partially open, EP=in progress. These are operator-reported
states, not physical snow or safety measurements.

The normalized label CSV requires columns:
resort,piste_id,piste_name_source,state_source,valid_time_utc,source_url,source_sha256,source_page,review_status

Only VERIFIED rows are accepted. A human-reviewed exact-name crosswalk to the
canonical piste ID is mandatory; no fuzzy match is performed. Each label retains
the original code, source PDF URL, page, and SHA-256. PA and EP are not collapsed.

Forecast feature JSONL requires:
resort,piste_id,init_time_utc,valid_time_utc,lead_hours,archived_at_utc,
feature_available_at_utc,feature_manifest_sha256,model_id,features

Pairing requires exact resort + canonical piste ID + valid time. Forecast
initialization must precede valid time; archive and feature availability must
not post-date initialization. Conflicting duplicate labels or feature records
are excluded.

Run:
python -m scripts.independent_backtest.opening_labels --labels labels_verified.csv --features piste_features.jsonl --out opening_pairs.json

PAIRED means only that auditable records were paired. It does not mean calibrated
or validated; this importer emits no probabilities.

Acquisition boundary: the public archive index and at least one original report
are discoverable, but this change does not claim that the full PDF archive has
been downloaded, parsed, crosswalked, or reviewed. The historical index was not
enumerable through the available web reader in this run. Raw report acquisition
and human review are prerequisites for real pairs.
