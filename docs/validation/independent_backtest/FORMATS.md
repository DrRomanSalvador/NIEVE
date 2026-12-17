# Forecast archive format (JSON Lines)

One forecast value per line, plus a metadata JSON (`source_id`, `source_url`, `retrieved_at_utc`, `license`,
`sha256` of the JSONL file, `forecast_kind = "nwp_forecast"`).

| Field | Rule |
|---|---|
| `model_id` | Forecast system name and version. Names matching cerra, era5, reanalysis, synthetic, fixture, demo are refused. |
| `init_time_utc` | Model initialisation time, ISO-8601 with `Z`/offset. |
| `published_at_utc` | Source-recorded time when the forecast became publicly available. Required; must be >= `init_time_utc` and < `valid_time_utc`. |\n| `lead_hours` | Positive; `valid_time_utc - init_time_utc` must equal it exactly. |
| `valid_time_utc` | Time the value is valid for. |
| `archived_at_utc` | When this value was captured in the independent archive. Must be >= `published_at_utc` and strictly earlier than the observation availability time (or `valid_time_utc` when that is unavailable). Equality is excluded. |
| `station_id`, `lat`, `lon`, `crs`, `elevation_m` | Target point; CRS mandatory; elevation mandatory for joining. |
| `variable`, `unit` | `snow_depth` (cm, m, mm), `swe` (mm, cm, m), `temperature_2m` (degC, K), `precipitation` (mm, m). |
| `member_id` | Ensemble member; members are averaged per key and `n_members` is kept. Default `deterministic`. |
| `value` | Finite number. |

The record hash is SHA-256 of the canonical JSON line. Source file hash is verified against metadata. Naive local timestamps are rejected if the IANA timezone maps them to an ambiguous or nonexistent wall time (DST transition); supply an explicit UTC offset instead. Observation CSVs may include `available_at` (same timezone rules), the time the observation became available to forecasters; if absent, `valid_time` is the conservative availability proxy.
