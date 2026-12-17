"""Frozen rolling-origin and spatial hold-out splits with leakage assertions."""
from __future__ import annotations

from datetime import timedelta

from .joins import Pair
from .schema import canonical_json, sha256_bytes


class LeakageError(AssertionError):
    pass


def rolling_origin(pairs: list[Pair], n_folds: int = 3, min_train_pairs: int = 10,
                   embargo_hours: float = 0.0, min_test_pairs: int = 10,
                   min_test_stations: int = 3):
    """Expanding-window folds over forecast init dates.

    Test fold k contains pairs whose init_time is in the k-th later block; the
    train set contains only pairs whose *valid_time* precedes the earliest test
    init_time minus the embargo (so no verifying observation of the training
    set post-dates the test forecast issue time).
    """
    if n_folds < 1 or min_train_pairs < 1 or min_test_pairs < 1 or min_test_stations < 1:
        raise ValueError("fold and sample thresholds must be positive integers")
    if not isinstance(embargo_hours, (int, float)) or not 0 <= embargo_hours < float("inf"):
        raise ValueError("embargo_hours must be finite and non-negative")
    if not pairs:
        return []
    inits = sorted({p.init_time for p in pairs})
    if len(inits) < n_folds + 1:
        return []
    block = len(inits) // (n_folds + 1)
    folds = []
    for k in range(1, n_folds + 1):
        start = inits[k * block]
        end = inits[(k + 1) * block] if k < n_folds else None
        test = [p for p in pairs if p.init_time >= start and (end is None or p.init_time < end)]
        cutoff = start - timedelta(hours=embargo_hours)
        train = [p for p in pairs if p.valid_time < cutoff]
        test_stations = len({p.station_id for p in test})
        if (len(train) < min_train_pairs or len(test) < min_test_pairs
                or test_stations < min_test_stations):
            continue
        assert_no_temporal_leakage(train, test, embargo_hours)
        folds.append({"fold": k, "train": train, "test": test, "test_init_start": start})
    return folds


def assert_no_temporal_leakage(train: list[Pair], test: list[Pair], embargo_hours: float = 0.0):
    t0 = min(p.init_time for p in test) - timedelta(hours=embargo_hours)
    bad = [p for p in train if p.valid_time >= t0]
    if bad:
        raise LeakageError(f"{len(bad)} training pairs verify at/after the first test forecast init")


def leave_one_station_out(pairs: list[Pair], min_train_stations: int = 2):
    stations = sorted({p.station_id for p in pairs})
    folds = []
    if len(stations) < min_train_stations + 1:
        return folds
    for held in stations:
        train = [p for p in pairs if p.station_id != held]
        test = [p for p in pairs if p.station_id == held]
        assert_no_spatial_leakage(train, test)
        folds.append({"held_out_station": held, "train": train, "test": test})
    return folds


def assert_no_spatial_leakage(train: list[Pair], test: list[Pair]):
    overlap = {p.station_id for p in train} & {p.station_id for p in test}
    if overlap:
        raise LeakageError(f"stations present in train and test: {sorted(overlap)}")


def freeze_spatial_holdout(station_ids: list[str], holdout_ids: list[str]) -> dict:
    """Freeze a spatial holdout *before* looking at any metric. Returns a manifest with its hash."""
    unknown = sorted(set(holdout_ids) - set(station_ids))
    if unknown:
        raise ValueError(f"HOLDOUT_UNKNOWN_STATIONS:{unknown}")
    manifest = {"all_stations": sorted(station_ids), "holdout_stations": sorted(set(holdout_ids))}
    manifest["manifest_sha256"] = sha256_bytes(canonical_json(manifest))
    return manifest


def spatial_holdout(pairs: list[Pair], manifest: dict):
    body = {k: manifest[k] for k in ("all_stations", "holdout_stations")}
    if sha256_bytes(canonical_json(body)) != manifest.get("manifest_sha256"):
        raise LeakageError("HOLDOUT_MANIFEST_HASH_MISMATCH")
    hold = set(manifest["holdout_stations"])
    train = [p for p in pairs if p.station_id not in hold]
    test = [p for p in pairs if p.station_id in hold]
    assert_no_spatial_leakage(train, test)
    return train, test
