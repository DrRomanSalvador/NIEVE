"""Auditable forecast/observation joins with leakage prevention."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
import math

from pyproj import Geod

from .schema import ForecastRecord, Observation, Station

GEOD = Geod(ellps="WGS84")


@dataclass(frozen=True)
class JoinConfig:
    max_distance_m: float = 1000.0      # explicit geodesic tolerance forecast point <-> station
    max_elevation_diff_m: float = 150.0  # explicit; both elevations required
    time_tolerance_s: int = 0            # valid_time must equal observation time within this

    def __post_init__(self):
        if not math.isfinite(self.max_distance_m) or self.max_distance_m <= 0:
            raise ValueError("max_distance_m must be finite and positive")
        if not math.isfinite(self.max_elevation_diff_m) or self.max_elevation_diff_m < 0:
            raise ValueError("max_elevation_diff_m must be finite and non-negative")
        if self.time_tolerance_s < 0:
            raise ValueError("time_tolerance_s must be non-negative")


@dataclass(frozen=True)
class Pair:
    model_id: str
    station_id: str
    resort: str
    elevation_m: float | None
    variable: str
    init_time: object
    valid_time: object
    lead_hours: float
    forecast: float
    observed: float
    n_members: int
    distance_m: float


def geodesic_m(lat1, lon1, lat2, lon2) -> float:
    return GEOD.inv(lon1, lat1, lon2, lat2)[2]


def dedupe_forecasts(records: list[ForecastRecord]):
    """Collapse identical duplicates; drop keys whose duplicates conflict."""
    groups = defaultdict(list)
    for r in records:
        groups[(r.model_id, r.init_time, r.lead_hours, r.station_id, r.variable, r.member_id)].append(r)
    kept, dropped = [], []
    for key, grp in groups.items():
        # A duplicate is identical only when its value AND all join/provenance
        # metadata agree. Equal values at different coordinates are not safe.
        signatures = {
            (round(g.value, 9), g.valid_time, round(g.lat, 7), round(g.lon, 7),
             None if g.elevation_m is None else round(g.elevation_m, 2),
             g.published_at, g.archived_at, g.source_id)
            for g in grp
        }
        if len(signatures) == 1:
            kept.append(grp[0])
            if len(grp) > 1:
                dropped.append({"key": _k(key), "code": "DUPLICATE_IDENTICAL_COLLAPSED", "count": len(grp)})
        else:
            dropped.append({"key": _k(key), "code": "AMBIGUOUS_FORECAST_CONFLICTING_DUPLICATES", "count": len(grp)})
    return kept, dropped


def dedupe_observations(records: list[Observation]):
    groups = defaultdict(list)
    for o in records:
        groups[(o.station_id, o.variable, o.valid_time)].append(o)
    kept, dropped = {}, []
    for key, grp in groups.items():
        signatures = {(round(g.value, 9), g.qc_flag, g.source_id, g.available_at) for g in grp}
        if len(signatures) == 1:
            kept[key] = grp[0]
            if len(grp) > 1:
                dropped.append({"key": _k(key), "code": "DUPLICATE_IDENTICAL_COLLAPSED", "count": len(grp)})
        else:
            dropped.append({"key": _k(key), "code": "AMBIGUOUS_OBSERVATION_CONFLICTING_DUPLICATES", "count": len(grp)})
    return kept, dropped


def _k(key):
    return [str(x) for x in key]


def join_pairs(forecasts: list[ForecastRecord], observations: list[Observation], stations: list[Station],
               cfg: JoinConfig = JoinConfig()):
    """Return (pairs, exclusions). Join key is the exact station_id; geodesic and
    elevation tolerances are an additional check, never a substitute."""
    by_station = {}
    exclusions = []
    for s in stations:
        if s.station_id in by_station:
            exclusions.append({"code": "AMBIGUOUS_STATION_REGISTRY_DUPLICATE_ID", "station_id": s.station_id})
        by_station[s.station_id] = None if s.station_id in by_station else s
    fc, fc_drop = dedupe_forecasts(forecasts)
    obs, obs_drop = dedupe_observations(observations)
    ambiguous_obs = {tuple(d["key"]) for d in obs_drop if d["code"].startswith("AMBIGUOUS")}
    exclusions += fc_drop + obs_drop
    obs_index = defaultdict(list)
    for (sid, var, t), o in obs.items():
        obs_index[(sid, var)].append((t, o))

    members = defaultdict(list)
    for r in fc:
        st = by_station.get(r.station_id)
        if st is None:
            exclusions.append({"code": "STATION_NOT_IN_REGISTRY" if r.station_id not in by_station else "STATION_REGISTRY_AMBIGUOUS",
                               "station_id": r.station_id})
            continue
        # Leakage guards
        if r.init_time >= r.valid_time:
            exclusions.append({"code": "LEAKAGE_INIT_NOT_BEFORE_VALID", "station_id": r.station_id}); continue
        dist = geodesic_m(r.lat, r.lon, st.lat, st.lon)
        if dist > cfg.max_distance_m:
            exclusions.append({"code": "SPATIAL_TOLERANCE_EXCEEDED", "station_id": r.station_id, "distance_m": round(dist, 1)}); continue
        if r.elevation_m is None or st.elevation_m is None:
            exclusions.append({"code": "ELEVATION_MISSING", "station_id": r.station_id}); continue
        if abs(r.elevation_m - st.elevation_m) > cfg.max_elevation_diff_m:
            exclusions.append({"code": "ELEVATION_TOLERANCE_EXCEEDED", "station_id": r.station_id}); continue
        tol = timedelta(seconds=cfg.time_tolerance_s)
        cands = [o for t, o in obs_index.get((r.station_id, r.variable), []) if abs(t - r.valid_time) <= tol]
        if (r.station_id, r.variable, str(r.valid_time)) in ambiguous_obs:
            exclusions.append({"code": "AMBIGUOUS_OBSERVATION", "station_id": r.station_id}); continue
        if not cands:
            exclusions.append({"code": "NO_OBSERVATION_AT_VALID_TIME", "station_id": r.station_id}); continue
        if len(cands) > 1:
            exclusions.append({"code": "AMBIGUOUS_MULTIPLE_OBSERVATIONS_IN_TOLERANCE", "station_id": r.station_id}); continue
        observation = cands[0]
        if r.published_at is None:
            exclusions.append({"code": "FORECAST_PUBLICATION_TIME_MISSING", "station_id": r.station_id}); continue
        # Publication, not later archive ingestion, determines whether the
        # forecast was available before the verifying observation was available.
        observation_available = observation.available_at or observation.valid_time
        if r.published_at >= observation_available:
            exclusions.append({"code": "FORECAST_NOT_AVAILABLE_BEFORE_OBSERVATION", "station_id": r.station_id,
                               "published_at": r.published_at.isoformat(),
                               "observation_available_at": observation_available.isoformat()}); continue
        if r.archived_at < r.published_at:
            exclusions.append({"code": "ARCHIVE_CAPTURED_BEFORE_PUBLICATION", "station_id": r.station_id}); continue
        if r.archived_at >= observation_available:
            exclusions.append({"code": "ARCHIVE_NOT_CAPTURED_BEFORE_OBSERVATION", "station_id": r.station_id,
                               "archived_at": r.archived_at.isoformat(),
                               "observation_available_at": observation_available.isoformat()}); continue
        members[(r.model_id, r.station_id, r.variable, r.init_time, r.lead_hours)].append((r, observation, dist, st))

    pairs = []
    for key, items in members.items():
        r0, o, dist, st = items[0]
        vals = [i[0].value for i in items]
        pairs.append(Pair(r0.model_id, r0.station_id, st.resort, st.elevation_m, r0.variable, r0.init_time,
                          r0.valid_time, r0.lead_hours, sum(vals) / len(vals), o.value, len(vals), dist))
    pairs.sort(key=lambda p: (p.model_id, p.station_id, p.variable, p.init_time, p.lead_hours))
    return pairs, exclusions
