"""Record schemas, unit/timezone/CRS normalisation and provenance checks."""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pyproj import CRS, Transformer

PROVENANCE_FIELDS = ("source_id", "source_url", "retrieved_at_utc", "license", "sha256")

# variable -> canonical unit and accepted (unit -> factor, offset) conversions: canonical = v*factor + offset
VARIABLES: dict[str, dict[str, Any]] = {
    "snow_depth": {"canonical": "cm", "units": {"cm": (1.0, 0.0), "m": (100.0, 0.0), "mm": (0.1, 0.0)}},
    "swe": {"canonical": "mm", "units": {"mm": (1.0, 0.0), "cm": (10.0, 0.0), "m": (1000.0, 0.0)}},
    "temperature_2m": {"canonical": "degC", "units": {"degC": (1.0, 0.0), "K": (1.0, -273.15)}},
    "precipitation": {"canonical": "mm", "units": {"mm": (1.0, 0.0), "m": (1000.0, 0.0)}},
}

# Anything that is not an operational forecast / in-situ observation is refused.
FORBIDDEN_SOURCE = re.compile(r"cerra|era5|reanaly|synthetic|fixture|demo|aggregate|annual|metadata", re.I)

# Deliberately empty until a human-reviewed source audit establishes the exact
# endpoint, dataset type and reuse licence. User-supplied sidecar metadata alone
# is never sufficient to promote arbitrary rows to empirical evidence.
TRUSTED_SOURCE_REGISTRY: dict[str, dict[str, str]] = {}


def is_trusted_source(meta: dict, expected_kind: str) -> bool:
    """Require an exact, code-reviewed registry match; metadata is not attestation."""
    source_id = str(meta.get("source_id", ""))
    entry = TRUSTED_SOURCE_REGISTRY.get(source_id)
    if not entry or entry.get("kind") != expected_kind:
        return False
    return (
        meta.get("source_url") == entry.get("source_url")
        and meta.get("license") == entry.get("license")
    )


class SchemaError(ValueError):
    """Raised with a stable machine-readable code as the first token."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def parse_time_utc(value: Any, tz_name: Optional[str] = None) -> datetime:
    """Parse an ISO-8601 timestamp to aware UTC.

    A timestamp with an explicit offset/Z is used as is. A naive timestamp is
    only accepted when the caller declares an IANA timezone; otherwise it is
    rejected (never assumed to be UTC).
    """
    if not isinstance(value, str) or not value:
        raise SchemaError("TIME_MISSING")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SchemaError(f"TIME_UNPARSEABLE:{value}") from exc
    if dt.tzinfo is None:
        if not tz_name:
            raise SchemaError(f"TIMEZONE_MISSING:{value}")
        try:
            zone = ZoneInfo(tz_name)
        except Exception as exc:  # unknown zone
            raise SchemaError(f"TIMEZONE_UNKNOWN:{tz_name}") from exc
        # Attaching ZoneInfo alone silently accepts nonexistent wall times and
        # chooses fold=0 for ambiguous ones. Round-trip both folds through UTC.
        candidates = [dt.replace(tzinfo=zone, fold=fold) for fold in (0, 1)]
        valid = [
            candidate for candidate in candidates
            if candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) == dt
        ]
        if not valid:
            raise SchemaError(f"TIMEZONE_NONEXISTENT_LOCAL:{value}:{tz_name}")
        offsets = {candidate.utcoffset() for candidate in valid}
        if len(offsets) > 1:
            raise SchemaError(f"TIMEZONE_AMBIGUOUS_LOCAL:{value}:{tz_name}")
        dt = valid[0]
    return dt.astimezone(timezone.utc)


def to_canonical_unit(variable: str, value: Any, unit: Any) -> float:
    if variable not in VARIABLES:
        raise SchemaError(f"VARIABLE_UNKNOWN:{variable}")
    table = VARIABLES[variable]["units"]
    if unit not in table:
        raise SchemaError(f"UNIT_INVALID:{variable}:{unit}")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise SchemaError(f"VALUE_NOT_NUMERIC:{value!r}") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise SchemaError("VALUE_NOT_FINITE")
    factor, offset = table[unit]
    canonical = number * factor + offset
    if variable in {"snow_depth", "swe", "precipitation"} and canonical < 0:
        raise SchemaError(f"VALUE_NEGATIVE_FOR_NONNEGATIVE_VARIABLE:{variable}")
    return canonical


def to_wgs84(lon_or_x: float, lat_or_y: float, crs: Any) -> tuple[float, float]:
    """Return (lat, lon) in EPSG:4326. CRS must be declared and known."""
    if not crs:
        raise SchemaError("CRS_MISSING")
    try:
        src = CRS.from_user_input(crs)
    except Exception as exc:
        raise SchemaError(f"CRS_UNKNOWN:{crs}") from exc
    try:
        x, y = float(lon_or_x), float(lat_or_y)
        if not math.isfinite(x) or not math.isfinite(y):
            raise SchemaError("COORDINATES_NOT_FINITE")
        tr = Transformer.from_crs(src, CRS.from_epsg(4326), always_xy=True)
        lon, lat = tr.transform(x, y)
    except SchemaError:
        raise
    except Exception as exc:
        raise SchemaError(f"COORDINATE_TRANSFORM_FAILED:{crs}") from exc
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or lat != lat or lon != lon:
        raise SchemaError(f"COORDINATES_OUT_OF_RANGE:{crs}")
    return lat, lon


def check_provenance(meta: dict) -> list[str]:
    """List missing/invalid provenance fields for a source envelope."""
    problems = [f"PROVENANCE_MISSING:{f}" for f in PROVENANCE_FIELDS if not meta.get(f)]
    sid = str(meta.get("source_id", ""))
    if FORBIDDEN_SOURCE.search(sid) or FORBIDDEN_SOURCE.search(str(meta.get("model_id", ""))):
        problems.append(f"SOURCE_NOT_OPERATIONAL:{sid}")
    if meta.get("sha256") and not re.fullmatch(r"[0-9a-f]{64}", str(meta["sha256"])):
        problems.append("PROVENANCE_SHA256_INVALID")
    return problems


@dataclass(frozen=True)
class Station:
    station_id: str
    lat: float
    lon: float
    elevation_m: Optional[float]
    resort: str = "UNASSIGNED"

    @staticmethod
    def from_dict(d: dict) -> "Station":
        lat, lon = to_wgs84(d["x"] if "x" in d else d["lon"], d["y"] if "y" in d else d["lat"], d.get("crs"))
        if not d.get("station_id"):
            raise SchemaError("STATION_ID_MISSING")
        elev = d.get("elevation_m")
        elev = None if elev is None else float(elev)
        if elev is not None and not math.isfinite(elev):
            raise SchemaError("STATION_ELEVATION_NOT_FINITE")
        return Station(str(d["station_id"]), lat, lon, elev, d.get("resort") or "UNASSIGNED")


@dataclass(frozen=True)
class Observation:
    station_id: str
    variable: str
    valid_time: datetime  # UTC
    value: float  # canonical unit
    qc_flag: str
    source_id: str
    available_at: Optional[datetime] = None  # when this observation became available to forecasters


@dataclass(frozen=True)
class ForecastRecord:
    model_id: str
    source_id: str
    init_time: datetime
    lead_hours: float
    valid_time: datetime
    station_id: str
    lat: float
    lon: float
    elevation_m: Optional[float]
    variable: str
    member_id: str
    value: float
    archived_at: datetime
    record_sha256: str = field(default="")
    published_at: Optional[datetime] = None  # when this forecast became publicly available


QC_OK = {"OK", "GOOD", "0", "VALID"}
