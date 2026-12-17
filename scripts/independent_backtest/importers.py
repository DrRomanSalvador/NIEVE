"""Adapters that turn official exports into validated records.

Observation adapter: official SAIH/CHE/ERHIN CSV or JSON export + a sidecar
metadata dict (provenance, timezone, units, CRS). Nothing is fetched here and
no authentication is touched: the operator supplies a file they are entitled
to use. Rows failing validation are returned as rejections with a code.

Forecast archive: JSON Lines, one forecast value per line, plus a metadata
envelope file (see docs/validation/independent_backtest/FORMATS.md).
"""
from __future__ import annotations

import csv
import io
import json
import math
from datetime import timedelta
from pathlib import Path
from typing import Any

from .schema import (
    FORBIDDEN_SOURCE, ForecastRecord, Observation, SchemaError, Station, canonical_json,
    check_provenance, parse_time_utc, sha256_bytes, to_canonical_unit, to_wgs84,
)

DEFAULT_COLUMNS = {"station_id": "station_id", "time": "timestamp", "value": "value", "qc": "qc"}


class ImportResult:
    def __init__(self) -> None:
        self.records: list = []
        self.rejections: list[dict] = []
        self.provenance_problems: list[str] = []
        self.file_sha256: str | None = None
        self.metadata: dict = {}

    def reject(self, row: Any, code: str) -> None:
        self.rejections.append({"row": row, "code": code})


def load_observations(path: str | Path, meta: dict, columns: dict | None = None) -> ImportResult:
    """Load observations from CSV or JSON.

    meta requires: provenance fields, variable, unit, timezone (IANA name; used
    only for naive timestamps), observation_kind == 'in_situ_observation'.
    The declared sha256 must equal the file's actual SHA-256.
    """
    res = ImportResult()
    raw = Path(path).read_bytes()
    res.file_sha256 = sha256_bytes(raw)
    res.metadata = dict(meta)
    res.provenance_problems = check_provenance(meta)
    if meta.get("sha256") and meta["sha256"] != res.file_sha256:
        res.provenance_problems.append("PROVENANCE_SHA256_MISMATCH")
    if meta.get("observation_kind") != "in_situ_observation":
        res.provenance_problems.append("OBSERVATION_KIND_NOT_IN_SITU")
    for key in ("variable", "unit"):
        if not meta.get(key):
            res.provenance_problems.append(f"METADATA_MISSING:{key}")
    if res.provenance_problems:
        return res  # refuse to ingest rows from an unprovenanced file
    cols = {**DEFAULT_COLUMNS, **(columns or {})}
    text = raw.decode("utf-8-sig")
    if str(path).lower().endswith(".json"):
        payload = json.loads(text)
        rows = payload["records"] if isinstance(payload, dict) else payload
    else:
        rows = list(csv.DictReader(io.StringIO(text), delimiter=meta.get("delimiter", ",")))
    ok_qc = {q.upper() for q in meta.get("qc_ok_values", ["OK", "GOOD", "0", "VALID"])}
    for row in rows:
        try:
            sid = str(row[cols["station_id"]]).strip()
            if not sid:
                raise SchemaError("STATION_ID_MISSING")
            t = parse_time_utc(row[cols["time"]], meta.get("timezone"))
            v = to_canonical_unit(meta["variable"], row[cols["value"]], row.get(cols.get("unit", "unit"), meta["unit"]))
            qc = str(row.get(cols["qc"], "UNKNOWN")).strip().upper()
            if qc not in ok_qc:
                raise SchemaError(f"QC_NOT_OK:{qc}")
            available_raw = row.get(cols.get("available_at", "available_at"))
            available_at = parse_time_utc(available_raw, meta.get("timezone")) if available_raw else None
            if available_at is not None and available_at < t:
                raise SchemaError("OBSERVATION_AVAILABLE_BEFORE_VALID_TIME")
            res.records.append(Observation(sid, meta["variable"], t, v, qc, meta["source_id"], available_at))
        except (SchemaError, KeyError) as exc:
            res.reject(row, str(exc) if isinstance(exc, SchemaError) else f"COLUMN_MISSING:{exc}")
    return res


def load_stations(path: str | Path) -> tuple[list[Station], list[dict]]:
    """JSON list/envelope of {station_id, x|lon, y|lat, crs, elevation_m, resort}."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = payload["stations"] if isinstance(payload, dict) else payload
    stations, rejections = [], []
    for row in rows:
        try:
            stations.append(Station.from_dict(row))
        except (SchemaError, KeyError) as exc:
            rejections.append({"row": row, "code": str(exc)})
    return stations, rejections


def load_forecast_archive(path: str | Path, meta: dict) -> ImportResult:
    """Load a forecast archive (JSONL).

    Every line: model_id, init_time_utc, published_at_utc, lead_hours,
    valid_time_utc, station_id, lat, lon, crs, elevation_m, variable, unit,
    member_id, value, archived_at_utc. Publication and archive capture timestamps
    are checked independently against observation availability.
    """
    res = ImportResult()
    raw = Path(path).read_bytes()
    res.file_sha256 = sha256_bytes(raw)
    res.metadata = dict(meta)
    res.provenance_problems = check_provenance(meta)
    if meta.get("sha256") and meta["sha256"] != res.file_sha256:
        res.provenance_problems.append("PROVENANCE_SHA256_MISMATCH")
    if meta.get("forecast_kind") != "nwp_forecast":
        res.provenance_problems.append("FORECAST_KIND_NOT_NWP_FORECAST")
    if res.provenance_problems:
        return res
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        try:
            d = json.loads(line)
            model = str(d["model_id"])
            if FORBIDDEN_SOURCE.search(model):
                raise SchemaError(f"MODEL_NOT_A_FORECAST:{model}")
            init = parse_time_utc(d["init_time_utc"])
            valid = parse_time_utc(d["valid_time_utc"])
            archived = parse_time_utc(d["archived_at_utc"])
            published = parse_time_utc(d["published_at_utc"])
            lead = float(d["lead_hours"])
            if not math.isfinite(lead):
                raise SchemaError("LEAD_NOT_FINITE")
            if lead <= 0:
                raise SchemaError("LEAD_NOT_POSITIVE")
            if valid - init != timedelta(hours=lead):
                raise SchemaError("LEAD_INCONSISTENT")
            if published < init:
                raise SchemaError("FORECAST_PUBLISHED_BEFORE_INITIALISATION")
            if published >= valid:
                raise SchemaError("FORECAST_PUBLISHED_AFTER_VALID_TIME")
            if archived < published:
                raise SchemaError("ARCHIVE_CAPTURED_BEFORE_PUBLICATION")
            lat, lon = to_wgs84(d["lon"], d["lat"], d.get("crs"))
            val = to_canonical_unit(d["variable"], d["value"], d.get("unit"))
            elev = d.get("elevation_m")
            elev = None if elev is None else float(elev)
            if elev is not None and not math.isfinite(elev):
                raise SchemaError("FORECAST_ELEVATION_NOT_FINITE")
            digest = sha256_bytes(canonical_json(d))
            res.records.append(ForecastRecord(
                model, meta["source_id"], init, lead, valid, str(d["station_id"]), lat, lon,
                elev, d["variable"], str(d.get("member_id", "deterministic")),
                val, archived, digest, published))
        except (SchemaError, KeyError, ValueError, json.JSONDecodeError) as exc:
            res.reject(line[:200], str(exc) if isinstance(exc, SchemaError) else f"RECORD_INVALID:{type(exc).__name__}:{exc}")
    return res
