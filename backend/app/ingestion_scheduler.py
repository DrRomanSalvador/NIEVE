"""Scheduled, provenance-first ingestion of official public providers.

The scheduler is deliberately conservative: Open-Meteo snapshots and ECMWF NWP
forecasts are persisted in separate schemas. AEMET/SIAH/Copernicus remain observation
or source-discovery connectors and never manufacture missing measurements.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Header, HTTPException

from . import continuous_store
from .weather import forecast_bundle
from .continuous_ingestion import run_continuous_cycle, ingest_aemet_station_observations, ingest_metno_forecast
from .db import (persist_weather_snapshot, persist_normalized_observations,
                 persist_nwp_forecast_bundle, nwp_persistence_status)
from .ingestion import build_normalized_observations
from .ecmwf_open_data import (SOURCE_ID as ECMWF_SOURCE_ID, fetch_ecmwf_open_data, verify_s3_archive_bundle)
from .stratospheric_forecast import (fetch_stratospheric_forecast, persist_bundle as persist_stratospheric_bundle, classify_wind_reversal)

logger = logging.getLogger("nivo.ingestion")
router = APIRouter(prefix="/api/ingestion", tags=["official-ingestion"])

LAT, LON = 42.77, -0.36
RESORTS = {"formigal": (42.77, -0.36), "panticosa": (42.7044444, -0.2752778)}
STAC_URL = "https://stac.dataspace.copernicus.eu/v1/search"
AEMET_BASE = "https://opendata.aemet.es/opendata/api"
SAIH_URL = os.getenv("SAIH_EBRO_FEED_URL")
OBSERVATION_INTERVAL = 60 * 60
WEATHER_INTERVAL = 6 * 60 * 60
SATELLITE_INTERVAL = 24 * 60 * 60
METNO_INTERVAL = 3 * 60 * 60 + 15 * 60  # provider terms: never repeat identical requests within 3 hours
TIMEOUT = httpx.Timeout(15.0, connect=5.0)

_state: dict[str, dict[str, Any]] = {}
_cycle_lock = asyncio.Lock()
_mvp_cycle_lock = asyncio.Lock()
_metno_cycle_lock = asyncio.Lock()
_worker_task: asyncio.Task | None = None
_stop_event: asyncio.Event | None = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fingerprint(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _prune_ecmwf_raw_archive(root: Path) -> dict[str, int]:
    """Remove only expired GRIB files with a valid NIEVE ECMWF sidecar."""
    retention_days = int(os.getenv("ECMWF_RAW_ARCHIVE_RETENTION_DAYS", "5"))
    if not 1 <= retention_days <= 90:
        raise ValueError("ecmwf_raw_archive_retention_days_out_of_bounds")
    cutoff = _now() - timedelta(days=retention_days)
    removed_files = 0
    removed_bytes = 0
    for manifest_path in root.glob("*.grib2.json"):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("source_id") != ECMWF_SOURCE_ID:
                continue
            raw_name = manifest.get("file")
            if not isinstance(raw_name, str) or Path(raw_name).name != raw_name:
                continue
            retrieved = datetime.fromisoformat(
                str(manifest["retrieved_at_utc"]).replace("Z", "+00:00")
            )
            if retrieved.tzinfo is None or retrieved >= cutoff:
                continue
            raw_path = root / raw_name
            if raw_path.is_file():
                removed_bytes += raw_path.stat().st_size
                raw_path.unlink()
            manifest_path.unlink()
            removed_files += 1
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            # Unknown or malformed files are retained for manual inspection.
            continue
    return {"removed_files": removed_files, "removed_bytes": removed_bytes}


def _cleanup_new_ecmwf_archives(root: Path, before_names: set[str]) -> int:
    """Remove only GRIBs created by a mirror attempt that did not yield a bundle."""
    removed = 0
    for raw_path in root.glob("*.grib2"):
        if raw_path.name in before_names:
            continue
        manifest_path = raw_path.with_suffix(raw_path.suffix + ".json")
        try:
            raw_path.unlink()
            if manifest_path.exists():
                manifest_path.unlink()
            removed += 1
        except OSError:
            logger.warning("ecmwf_partial_archive_cleanup_failed file=%s", raw_path.name)
    return removed


def _set_status(name: str, *, status: str, source_url: str | None = None,
                product_id: str | None = None, observed_at: str | None = None,
                fetched_at: str | None = None, digest: str | None = None,
                error: str | None = None, detail: str | None = None,
                persisted_success: bool | None = None) -> None:
    old = _state.get(name, {})
    retained_observed = observed_at or old.get("observed_at")
    is_success = status in {"ONLINE", "NO_NEW_SCENE"} if persisted_success is None else persisted_success
    _state[name] = {
        "source": name,
        "status": status,
        "source_url": source_url or old.get("source_url"),
        "product_id": product_id or old.get("product_id"),
        "last_success_at": fetched_at if is_success else old.get("last_success_at"),
        "observed_at": retained_observed,
        "fetched_at": fetched_at or old.get("fetched_at"),
        "staleness_seconds": None if not retained_observed else max(0, int((_now() - datetime.fromisoformat(retained_observed.replace("Z", "+00:00"))).total_seconds())),
        "payload_sha256": digest or old.get("payload_sha256"),
        "error_type": error,
        "detail": detail or old.get("detail"),
    }


def _snapshot_status() -> dict:
    result = {}
    for key, value in _state.items():
        item = dict(value)
        item["staleness_seconds"] = (
            None if not item.get("observed_at")
            else max(0, int((_now() - datetime.fromisoformat(item["observed_at"].replace("Z", "+00:00"))).total_seconds()))
        )
        result[key] = item
    return result


async def ingest_open_meteo(resort: str = "formigal") -> dict:
    lat, lon = RESORTS[resort]
    pilot_commercial = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    if pilot_commercial:
        _set_status(
            "open_meteo_" + resort, status="DISABLED",
            detail="OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_PILOT; neither Free nor Customer API is called",
        )
        return {
            "status": "DISABLED", "persisted": False,
            "reason": "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_PILOT",
        }
    api_key = os.getenv("OPEN_METEO_API_KEY", "").strip()
    base = os.getenv("OPEN_METEO_BASE_URL", "https://customer-api.open-meteo.com/v1/forecast").strip()
    try:
        mode = "open_meteo" if api_key and base.startswith("https://customer-api.open-meteo.com/") else "public"
        bundle = await forecast_bundle(lat, lon, mode)
        meta = bundle.get("metadata", {})
        accepted_sources = {"open_meteo"} if mode == "open_meteo" else {"open_meteo_public"}
        if meta.get("synthetic") or meta.get("source") not in accepted_sources:
            raise RuntimeError("provider_returned_non_live_or_synthetic_bundle")
        if len(bundle.get("data", [])) != 336:
            raise ValueError("expected_exactly_336_hourly_rows")
        if meta.get("stale") is True:
            _set_status(f"open_meteo_{resort}", status="DEGRADED",
                        source_url=base if mode == "open_meteo" else "https://api.open-meteo.com/v1/forecast",
                        observed_at=meta.get("fetched_at"), fetched_at=meta.get("fetched_at"),
                        digest=meta.get("snapshot_sha256"),
                        detail=f"stale cached snapshot retained; snapshot_id={meta.get('snapshot_id')}; no new capture persisted")
            return {"status": "DEGRADED", "snapshot_id": meta.get("snapshot_id"),
                    "snapshot_sha256": meta.get("snapshot_sha256"), "persisted": False,
                    "detail": "stale provider cache was not written as a new capture"}
        persisted = await persist_weather_snapshot(bundle)
        bundle["metadata"].update(persisted)
        records = build_normalized_observations(resort, bundle, {})
        observation_result = await persist_normalized_observations(records) if records else {"persisted": True, "attempted": 0}
        observations_persisted = observation_result["persisted"]
        _set_status(
            f"open_meteo_{resort}", status="ONLINE" if observations_persisted else "DEGRADED",
            source_url="https://api.open-meteo.com/v1/forecast" if mode == "public" else base,
            observed_at=meta.get("fetched_at"), fetched_at=meta.get("fetched_at"),
            digest=meta.get("snapshot_sha256"), detail=f"snapshot_id={meta.get('snapshot_id')}; rows=336; normalized_records={len(records)}",
        )
        return {"status": "ONLINE" if observations_persisted else "DEGRADED",
                "snapshot_id": meta.get("snapshot_id"), "snapshot_sha256": meta.get("snapshot_sha256"),
                "capture_id": meta.get("capture_id"), "persisted": True,
                "normalized_observations": len(records), "observations_persisted": observations_persisted,
                "observation_persistence": observation_result}
    except Exception as exc:
        previous = _state.get(f"open_meteo_{resort}", {})
        detail = str(exc)
        cause = exc.__cause__
        if cause is not None:
            detail += f"; cause={type(cause).__name__}"
            http_status = getattr(getattr(cause, "response", None), "status_code", None)
            if http_status is not None:
                detail += f"; http_status={int(http_status)}"
        api_key = os.getenv("OPEN_METEO_API_KEY", "").strip()
        if api_key:
            detail = detail.replace(api_key, "[redacted]")
        detail = detail[:180]
        _set_status(f"open_meteo_{resort}", status="DEGRADED" if previous.get("last_success_at") else "UNAVAILABLE",
                    source_url=base, error=type(exc).__name__, detail=detail)
        logger.warning("ingestion_open_meteo_failed resort=%s error=%s detail=%s",
                       resort, type(exc).__name__, detail)
        return {"status": _state[f"open_meteo_{resort}"]["status"], "persisted": False,
                "error_type": type(exc).__name__, "detail": detail}


async def ingest_ecmwf() -> dict:
    """Fetch same-cycle IFS/AIFS/ENS via ordered mirrors and persist NWP values.

    Raw GRIB archiving is enabled only on a verified persistent mount. Until
    that mount is configured, NWP rows continue to persist in PostgreSQL and
    the source is explicitly marked DEGRADED (no raw archive retained).
    """
    if os.getenv("ECMWF_OPEN_DATA_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        _set_status("ecmwf_open_data", status="DISABLED",
                    source_url="https://registry.opendata.aws/ecmwf-forecasts/",
                    detail="Explicit feature flag is false; no external request or persistence attempted.")
        return {"status": "DISABLED", "persisted": False}
    try:
        raw_archive_setting = os.getenv("ECMWF_RAW_ARCHIVE_DIR", "").strip()
        mount_setting = os.getenv("ECMWF_RAW_ARCHIVE_MOUNT", "").strip()
        require_archive = os.getenv("ECMWF_REQUIRE_RAW_ARCHIVE", "false").strip().lower() in {"1", "true", "yes", "on"}
        raw_archive_dir: Path | None = None
        archive_status = "NOT_CONFIGURED"
        archive_prune: dict[str, int] | None = None
        raw_archive_s3 = None
        if os.getenv("ECMWF_RAW_ARCHIVE_S3_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}:
            raw_archive_s3 = {
                "endpoint_url": os.getenv("ECMWF_S3_ENDPOINT", "").strip(),
                "bucket": os.getenv("ECMWF_S3_BUCKET", "").strip(),
                "region": os.getenv("ECMWF_S3_REGION", "auto").strip() or "auto",
                "access_key_id": os.getenv("ECMWF_S3_ACCESS_KEY_ID", "").strip(),
                "secret_access_key": os.getenv("ECMWF_S3_SECRET_ACCESS_KEY", "").strip(),
                "addressing_style": os.getenv("ECMWF_S3_ADDRESSING_STYLE", "virtual").strip() or "virtual",
            }
            if all(raw_archive_s3[key] for key in ("endpoint_url", "bucket", "access_key_id", "secret_access_key")):
                archive_status = "S3_CONFIGURED"
            else:
                raw_archive_s3 = None
                archive_status = "S3_CONFIGURATION_INCOMPLETE"

        if raw_archive_setting and mount_setting:
            mount_path = Path(mount_setting).expanduser().resolve()
            candidate_dir = Path(raw_archive_setting).expanduser().resolve()
            if (mount_path.is_mount()
                    and (candidate_dir == mount_path or mount_path in candidate_dir.parents)):
                candidate_dir.mkdir(parents=True, exist_ok=True)
                raw_archive_dir = candidate_dir
                archive_status = "VERIFIED"
                archive_prune = _prune_ecmwf_raw_archive(raw_archive_dir)
            else:
                archive_status = "MOUNT_NOT_VERIFIED"
        elif raw_archive_setting or mount_setting:
            archive_status = "MOUNT_CONFIGURATION_INCOMPLETE"
        if raw_archive_dir is not None:
            raw_archive_s3 = None
            archive_status = "FILESYSTEM_CONFIGURED"
        elif raw_archive_s3 is not None:
            archive_status = "S3_CONFIGURED"

        if require_archive and raw_archive_dir is None and raw_archive_s3 is None:
            detail = f"raw_archive_required_but_unavailable:{archive_status}"
            _set_status(
                "ecmwf_open_data", status="UNAVAILABLE",
                source_url="https://www.ecmwf.int/en/forecasts/datasets/open-data",
                error="PersistentArchiveUnavailable", detail=detail,
            )
            return {"status": "UNAVAILABLE", "persisted": False,
                    "nwp_persisted": False, "raw_archive_persisted": False,
                    "raw_archive_status": archive_status, "detail": detail}

        configured_mirrors = os.getenv(
            "ECMWF_OPEN_DATA_MIRRORS", "google,aws,azure,ecmwf"
        )
        mirrors = list(dict.fromkeys(
            item.strip().lower() for item in configured_mirrors.split(",") if item.strip()
        ))
        allowed_mirrors = {"google", "aws", "azure", "ecmwf"}
        if not mirrors or any(item not in allowed_mirrors for item in mirrors):
            _set_status(
                "ecmwf_open_data", status="UNAVAILABLE",
                source_url="https://www.ecmwf.int/en/forecasts/datasets/open-data",
                detail="ECMWF_OPEN_DATA_MIRRORS must be a non-empty ordered subset of google,aws,azure,ecmwf.",
            )
            return {"status": "UNAVAILABLE", "persisted": False,
                    "detail": "ECMWF_OPEN_DATA_MIRRORS_INVALID",
                    "raw_archive_persisted": False, "raw_archive_status": archive_status}

        attempts: list[dict[str, Any]] = []
        bundle = None
        for mirror in mirrors:
            before_names = (
                {path.name for path in raw_archive_dir.glob("*.grib2")}
                if raw_archive_dir is not None else set()
            )
            try:
                fetch_options = {
                    "raw_archive_dir": raw_archive_dir,
                    "transport_mirror": mirror,
                }
                if raw_archive_s3 is not None:
                    fetch_options["raw_archive_s3"] = raw_archive_s3
                candidate = await fetch_ecmwf_open_data(
                    *RESORTS["formigal"], **fetch_options,
                )
                if candidate.get("status") != "AVAILABLE" or candidate.get("persistable") is not True:
                    removed_partial = (
                        _cleanup_new_ecmwf_archives(raw_archive_dir, before_names)
                        if raw_archive_dir is not None else 0
                    )
                    attempts.append({
                        "mirror": mirror,
                        "status": candidate.get("status", "UNAVAILABLE"),
                        "failed_product": candidate.get("failed_product"),
                        "error_type": candidate.get("error_type"),
                        "removed_partial_archives": removed_partial,
                    })
                    continue

                if raw_archive_s3 is not None:
                    verify_s3_archive_bundle(candidate, raw_archive_s3)
                elif raw_archive_dir is not None:
                    # Verify every immutable raw GRIB and sidecar before NWP persistence.
                    for raw_run in candidate.get("runs", []):
                        raw_name = raw_run.get("raw_archive_file")
                        if not raw_name or Path(raw_name).name != raw_name:
                            raise RuntimeError("ecmwf_raw_archive_file_name_invalid")
                        raw_path = raw_archive_dir / raw_name
                        manifest_path = raw_path.with_suffix(raw_path.suffix + ".json")
                        if not raw_path.is_file() or not manifest_path.is_file():
                            raise RuntimeError("ecmwf_raw_archive_or_manifest_missing")
                        with raw_path.open("rb") as raw_handle:
                            actual_sha256 = hashlib.file_digest(raw_handle, "sha256").hexdigest()
                        try:
                            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                        except (OSError, json.JSONDecodeError) as exc:
                            raise RuntimeError("ecmwf_raw_archive_manifest_invalid") from exc
                        if (raw_path.stat().st_size != int(raw_run["raw_bytes"])
                                or actual_sha256 != raw_run["raw_sha256"]
                                or manifest.get("file") != raw_name
                                or manifest.get("bytes") != int(raw_run["raw_bytes"])
                                or manifest.get("sha256") != raw_run["raw_sha256"]
                                or manifest.get("transport_mirror") != mirror):
                            raise RuntimeError("ecmwf_raw_archive_verification_failed")
                else:
                    # Even without a raw archive, require complete source-file digests
                    # before allowing decoded values into the NWP tables.
                    runs = candidate.get("runs", [])
                    if not runs or any(
                        len(str(run.get("raw_sha256", ""))) != 64
                        or int(run.get("raw_bytes", 0)) <= 0
                        for run in runs
                    ):
                        raise RuntimeError("ecmwf_temporary_raw_integrity_metadata_missing")
                bundle = candidate
                break
            except Exception as exc:
                removed_partial = (
                    _cleanup_new_ecmwf_archives(raw_archive_dir, before_names)
                    if raw_archive_dir is not None else 0
                )
                attempts.append({
                    "mirror": mirror,
                    "status": "ARCHIVE_OR_TRANSPORT_ERROR",
                    "error_type": type(exc).__name__,
                    "removed_partial_archives": removed_partial,
                })

        if bundle is None:
            previous = _state.get("ecmwf_open_data", {})
            status = "DEGRADED" if previous.get("last_success_at") else "UNAVAILABLE"
            detail = "all_ecmwf_mirrors_failed; attempts=" + json.dumps(
                attempts, sort_keys=True, separators=(",", ":")
            )
            _set_status(
                "ecmwf_open_data", status=status,
                source_url="https://www.ecmwf.int/en/forecasts/datasets/open-data",
                error="AllMirrorsUnavailable", detail=detail,
            )
            return {"status": status, "persisted": False, "nwp_persisted": False,
                    "mirror_attempts": attempts, "archive_prune": archive_prune,
                    "raw_archive_persisted": False, "raw_archive_status": archive_status}

        digest = _fingerprint({
            "transport_mirror": bundle["transport_mirror"],
            "raw_sha256": [run["raw_sha256"] for run in bundle["runs"]],
        })
        persistence = await persist_nwp_forecast_bundle(bundle)
        if not persistence.get("persisted"):
            status = persistence.get("status", "PERSISTENCE_FAILED")
            _set_status("ecmwf_open_data", status="DEGRADED",
                        source_url="https://www.ecmwf.int/en/forecasts/datasets/open-data",
                        observed_at=bundle.get("run_issued_at_utc"),
                        fetched_at=_now().isoformat(), digest=digest,
                        detail=f"mirror={bundle['transport_mirror']}; provider_downloaded=true; persistence={status}")
            return {"status": "DEGRADED", "persisted": False, "nwp_persisted": False,
                    "provider_status": "AVAILABLE", "transport_mirror": bundle["transport_mirror"],
                    "persistence": persistence, "archive_prune": archive_prune,
                    "raw_archive_persisted": False, "raw_archive_status": archive_status}

        if raw_archive_dir is not None or raw_archive_s3 is not None:
            status = "ONLINE"
            archive_status = "VERIFIED"
            archive_backend = "s3" if raw_archive_s3 is not None else "filesystem"
            detail = f"mirror={bundle['transport_mirror']}; raw_archive=VERIFIED; archive_backend={archive_backend}; models=IFS,AIFS_SINGLE,IFS_ENSEMBLE; runs={persistence['runs']}; values={persistence['values']}; ensemble_members=50"
        else:
            status = "DEGRADED"
            detail = f"mirror={bundle['transport_mirror']}; raw_archive={archive_status}; nwp_rows_persisted=true; models=IFS,AIFS_SINGLE,IFS_ENSEMBLE; runs={persistence['runs']}; values={persistence['values']}; ensemble_members=50"
        _set_status("ecmwf_open_data", status=status,
                    source_url="https://www.ecmwf.int/en/forecasts/datasets/open-data",
                    observed_at=bundle["run_issued_at_utc"],
                    fetched_at=bundle["retrieved_at_utc"], digest=digest,
                    detail=detail, persisted_success=True)
        return {"status": status, "persisted": True, "nwp_persisted": True,
                "raw_archive_persisted": raw_archive_dir is not None or raw_archive_s3 is not None,
                "raw_archive_status": archive_status,
                "transport_mirror": bundle["transport_mirror"],
                "run_issued_at_utc": bundle["run_issued_at_utc"],
                "mirror_attempts": attempts, "persistence": persistence,
                "archive_prune": archive_prune}
    except Exception as exc:
        previous = _state.get("ecmwf_open_data", {})
        _set_status("ecmwf_open_data", status="DEGRADED" if previous.get("last_success_at") else "UNAVAILABLE",
                    source_url="https://www.ecmwf.int/en/forecasts/datasets/open-data", error=type(exc).__name__)
        logger.warning("ingestion_ecmwf_failed error=%s", type(exc).__name__)
        return {"status": _state["ecmwf_open_data"]["status"],
                "persisted": False, "nwp_persisted": False,
                "raw_archive_persisted": False, "error_type": type(exc).__name__}


async def ingest_noaa_gfs_stratosphere() -> dict:
    """Acquire and persist NOAA GFS global 60N/10hPa diagnostics."""
    source_key = "noaa_gfs_stratosphere_10hpa"
    if os.getenv("GFS_STRATOSPHERE_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        _set_status(source_key, status="DISABLED",
                    source_url="https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25",
                    fetched_at=_now().isoformat(),
                    detail="GFS_STRATOSPHERE_ENABLED is disabled.")
        try:
            continuous_store.put(
                source_key, None, status="DISABLED",
                source_url="https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25",
                extra={"reason": "GFS_STRATOSPHERE_ENABLED is disabled"},
            )
        except Exception:
            logger.exception("noaa_gfs_stratosphere_status_persistence_failed")
        return {"status": "DISABLED", "persisted": False}
    previous_attempt = _state.get(source_key, {}).get("fetched_at")
    min_interval = max(3600, int(os.getenv("GFS_STRATOSPHERE_MIN_INTERVAL_SECONDS", "21600")))
    if previous_attempt:
        try:
            elapsed = (_now() - datetime.fromisoformat(previous_attempt.replace("Z", "+00:00"))).total_seconds()
            if 0 <= elapsed < min_interval:
                return {"status": "SKIPPED_RECENT_ATTEMPT", "persisted": False,
                        "retry_after_seconds": int(min_interval - elapsed)}
        except (TypeError, ValueError):
            pass
    try:
        bundle = await fetch_stratospheric_forecast()
        if bundle.get("status") != "AVAILABLE" or bundle.get("persistable") is not True:
            raise RuntimeError(json.dumps({"error_code": bundle.get("error_code", "GFS_STRATOSPHERE_UNAVAILABLE"), "attempts": bundle.get("attempts", [])}, sort_keys=True))
        persistence = await asyncio.to_thread(persist_stratospheric_bundle, bundle)
        if not persistence.get("persisted"):
            raise RuntimeError(json.dumps({
                "status": persistence.get("status", "GFS_STRATOSPHERE_PERSISTENCE_FAILED"),
                "error_type": persistence.get("error_type"),
                "detail": persistence.get("error_detail"),
            }, sort_keys=True))
        wind = sorted(
            (item for item in bundle["values"] if item["parameter"] == "u"),
            key=lambda item: int(item["lead_hours"]),
        )
        payload = {
            "source_id": bundle["source_id"], "model_id": bundle["model_id"],
            "run_issued_at_utc": bundle["run_issued_at_utc"],
            "retrieved_at_utc": bundle["retrieved_at_utc"], "level_hpa": 10,
            "latitude_deg": 60.0, "spatial_support": "GLOBAL_ZONAL_CIRCLE_60N_10HPA",
            "forecast_only": True, "raw_sha256": bundle["raw_sha256"],
            "raw_bytes": bundle["raw_bytes"], "raw_archive_status": "NOT_RETAINED",
            "values": [{**item, "wind_regime_signal": classify_wind_reversal(item["value"])}
                       for item in wind],
            "wave_diagnostics": [item for item in bundle["values"]
                                 if item["parameter"] in {"z", "z_wave2"}],
            "limitations": [
                "global stratospheric circulation indicator; not a Pyrenees snowfall forecast",
                "forecast wind reversal is not confirmation of a major sudden stratospheric warming",
                "wave amplitudes have no climatological anomaly threshold or calibrated event probability",
                "stratospheric anomalies do not deterministically imply extreme snowfall in the Pyrenees",
                "raw GRIB is not retained; checksum and decoded immutable diagnostics are stored",
            ],
        }
        continuous_store.put(
            source_key, payload, status="DEGRADED", source_url=bundle["source_url"],
            extra={
                "run_issued_at_utc": bundle["run_issued_at_utc"],
                "raw_sha256": bundle["raw_sha256"], "raw_archive_status": "NOT_RETAINED",
                "persistence": persistence, "model": "NOAA GFS",
                "level_hpa": 10, "latitude_deg": 60.0,
            },
        )
        _set_status(
            source_key, status="DEGRADED", source_url=bundle["source_url"],
            observed_at=bundle["run_issued_at_utc"], fetched_at=bundle["retrieved_at_utc"],
            digest=bundle["raw_sha256"],
            detail=f"global_60N_10hPa_diagnostics_persisted=true; leads={len(wind)}; raw_archive=NOT_RETAINED",
            persisted_success=True,
        )
        logger.info("noaa_gfs_stratosphere_ingestion_persisted run=%s leads=%s values=%s raw_bytes=%s",
                    bundle["run_issued_at_utc"], len(wind), persistence.get("values"), bundle["raw_bytes"])
        return {
            "status": "DEGRADED", "persisted": True,
            "run_issued_at_utc": bundle["run_issued_at_utc"],
            "values": persistence.get("values"), "raw_archive_persisted": False,
        }
    except Exception as exc:
        previous = _state.get(source_key, {})
        has_previous_success = bool(previous.get("last_success_at"))
        if not has_previous_success:
            try:
                persisted_previous = continuous_store.get(source_key, allow_last_success=True)
                has_previous_success = bool((persisted_previous or {}).get("last_success_at"))
            except Exception:
                logger.exception("noaa_gfs_stratosphere_previous_success_lookup_failed")
        status = "DEGRADED" if has_previous_success else "UNAVAILABLE"
        logger.exception("noaa_gfs_stratosphere_ingestion_failed")
        detail = str(exc)[:240]
        _set_status(
            source_key, status=status,
            source_url="https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25",
            fetched_at=_now().isoformat(), error=type(exc).__name__, detail=detail,
        )
        try:
            continuous_store.put(
                source_key, None, status=status,
                source_url="https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25",
                extra={"error_type": type(exc).__name__, "detail": detail},
            )
        except Exception:
            logger.exception("noaa_gfs_stratosphere_status_persistence_failed")
        return {"status": status, "persisted": False, "error_type": type(exc).__name__}


async def _aemet_get_json(client: httpx.AsyncClient, path: str, api_key: str) -> Any:
    response = await client.get(f"{AEMET_BASE}/{path.lstrip('/')}", params={"api_key": api_key})
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and payload.get("estado") == 200 and payload.get("datos"):
        data_response = await client.get(payload["datos"])
        data_response.raise_for_status()
        if len(data_response.content) > 20 * 1024 * 1024:
            raise ValueError("aemet_data_payload_oversized")
        return json.loads(data_response.content.decode("iso-8859-15"))
    return payload


async def ingest_aemet() -> dict:
    api_key = os.getenv("AEMET_API_KEY")
    if not api_key:
        _set_status("aemet", status="UNCONFIGURED", source_url="https://opendata.aemet.es/opendata/api",
                    detail="UNCONFIGURED_API_KEY")
        return {"status": "UNCONFIGURED", "detail": "UNCONFIGURED_API_KEY"}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
            # AEMET official mountain snow forecast for the Aragonese Pyrenees.
            bpa = await _aemet_get_json(client, "prediccion/especifica/nivologica/arn1", api_key)
            station_observations = await _aemet_get_json(client, "observacion/convencional/todas", api_key)
            bpa_digest = _fingerprint(bpa)
            station_digest = _fingerprint(station_observations)
        fetched = _now().isoformat()
        _set_status("aemet_bpa", status="ONLINE", source_url=f"{AEMET_BASE}/prediccion/especifica/nivologica/arn1",
                    fetched_at=fetched, digest=bpa_digest,
                    detail="AEMET BPA JSON retrieved; structured extraction is not yet mapped to a validated schema.")
        _set_status("aemet_stations", status="ONLINE", source_url=f"{AEMET_BASE}/observacion/convencional/todas",
                    fetched_at=fetched, digest=station_digest,
                    detail="AEMET conventional station observations retrieved; station selection and unit mapping pending.")
        return {"status": "ONLINE", "bpa_sha256": bpa_digest, "station_observations_sha256": station_digest,
                "bpa_records_extracted": 0, "station_records_extracted": 0,
                "detail": "raw AEMET feeds retrieved; normalized station/BPA records not yet mapped"}
    except Exception as exc:
        old = _state.get("aemet_bpa", {})
        _set_status("aemet_bpa", status="DEGRADED" if old.get("last_success_at") else "UNAVAILABLE",
                    source_url=f"{AEMET_BASE}/prediccion/especifica/nivologica/arn1", error=type(exc).__name__)
        return {"status": _state["aemet_bpa"]["status"], "error_type": type(exc).__name__}


async def ingest_saih() -> dict:
    if os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        _set_status("saih_ebro", status="UNCONFIGURED",
                    source_url="https://saihebro.es/datos/",
                    detail="COMMERCIAL_TERMS_NOT_VERIFIED; no SAIH feed ingestion in pilot mode")
        return {"status": "UNCONFIGURED", "reason": "COMMERCIAL_TERMS_NOT_VERIFIED"}
    if not SAIH_URL:
        _set_status("saih_ebro", status="UNCONFIGURED", detail="No verified public feed URL configured; no endpoint guessed.")
        return {"status": "UNCONFIGURED", "detail": "No verified public feed URL configured; endpoint not guessed."}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
            response = await client.get(SAIH_URL)
            response.raise_for_status()
            payload = response.json()
        digest = _fingerprint(payload)
        _set_status("saih_ebro", status="ONLINE", source_url=SAIH_URL, fetched_at=_now().isoformat(),
                    digest=digest, detail="feed fetched; station schema and units not yet mapped")
        return {"status": "ONLINE", "payload_sha256": digest, "records_extracted": 0}
    except Exception as exc:
        old = _state.get("saih_ebro", {})
        _set_status("saih_ebro", status="DEGRADED" if old.get("last_success_at") else "UNAVAILABLE",
                    source_url=SAIH_URL, error=type(exc).__name__)
        return {"status": _state["saih_ebro"]["status"], "error_type": type(exc).__name__}


async def discover_copernicus(collection: str, resort: str = "formigal") -> dict:
    lat, lon = RESORTS[resort]
    bbox = [lon - 0.12, lat - 0.08, lon + 0.12, lat + 0.08]
    since = (_now() - timedelta(days=8)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    until = _now().replace(microsecond=0).isoformat().replace("+00:00", "Z")
    body: dict[str, Any] = {"collections": [collection], "bbox": bbox,
                            "datetime": f"{since}/{until}", "limit": 20,
                            "sortby": [{"field": "properties.datetime", "direction": "desc"}]}
    if collection == "sentinel-2-l2a":
        body["query"] = {"eo:cloud_cover": {"lte": 40}}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
            response = await client.post(STAC_URL, json=body)
            response.raise_for_status()
            payload = response.json()
        features = payload.get("features", [])
        if not features:
            _set_status(collection, status="NO_NEW_SCENE", source_url=STAC_URL, fetched_at=_now().isoformat(),
                        detail="No matching scene in the queried interval.")
            return {"status": "NO_NEW_SCENE", "items": 0}
        item = features[0]
        props = item.get("properties", {})
        product_id = item.get("id")
        acquired = props.get("datetime") or props.get("start_datetime")
        digest = _fingerprint({"id": product_id, "properties": props, "assets": sorted(item.get("assets", {}))})
        previous_id = _state.get(collection, {}).get("product_id")
        discovery_status = "NO_NEW_SCENE" if previous_id == product_id else "ONLINE"
        _set_status(collection, status=discovery_status, source_url=STAC_URL, product_id=product_id,
                    observed_at=acquired, fetched_at=_now().isoformat(), digest=digest,
                    detail=f"catalogue_items={len(features)}; discovery_only=true; raster_download=false")
        return {"status": discovery_status, "items": len(features), "latest_product_id": product_id,
                "acquired_at": acquired, "assets": sorted(item.get("assets", {})),
                "downloaded": False, "processed": False}
    except Exception as exc:
        old = _state.get(collection, {})
        _set_status(collection, status="DEGRADED" if old.get("last_success_at") else "UNAVAILABLE",
                    source_url=STAC_URL, error=type(exc).__name__)
        return {"status": _state[collection]["status"], "error_type": type(exc).__name__}


async def run_ingestion_cycle(*, include_satellite: bool = False) -> dict:
    async with _cycle_lock:
        # MET Norway is the active durable resort forecast feed. The legacy
        # Open-Meteo free endpoint repeatedly returns HTTP 429 and is not polled
        # by the production scheduler; its adapter remains available for explicit
        # non-commercial experiments and regression tests.
        tasks = [ingest_aemet(), ingest_saih()]
        if os.getenv("ECMWF_OPEN_DATA_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}:
            tasks.append(ingest_ecmwf())
        if os.getenv("GFS_STRATOSPHERE_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}:
            tasks.append(ingest_noaa_gfs_stratosphere())
        if include_satellite:
            tasks.extend([
                discover_copernicus("sentinel-2-l2a", "formigal"),
                discover_copernicus("sentinel-1-grd", "formigal"),
                discover_copernicus("sentinel-2-l2a", "panticosa"),
                discover_copernicus("sentinel-1-grd", "panticosa"),
            ])
        _set_status("cnig_mdt", status="UNCONFIGURED",
                    source_url="https://centrodedescargas.cnig.es/CentroDescargas/",
                    detail="Static MDT02/MDT05 product/tile resolver and download are not yet implemented.")
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return {"started_at": _now().isoformat(),
                "results": [({"status": "DEGRADED", "error_type": type(x).__name__} if isinstance(x, Exception) else x) for x in results],
                "sources": _snapshot_status()}


async def run_mvp_ingestion_cycle(*, include_satellite: bool = True) -> dict:
    """Run the full official + continuous ingestion pipeline as one serialized cycle."""
    async with _mvp_cycle_lock:
        # Persist lightweight operational feeds before the heavier ECMWF GRIB transfer.
        try:
            continuous = await run_continuous_cycle(
                include_satellite=include_satellite, include_weather=False,
            )
        except Exception as exc:
            logger.exception("continuous_ingestion_cycle_unexpected_failure")
            continuous = {"status": "ERROR", "error": type(exc).__name__}
        official = await run_ingestion_cycle(include_satellite=include_satellite)
        return {"continuous": continuous, "official": official}


async def run_hourly_observation_cycle() -> dict:
    """Persist both AEMET station observations independently of the 6-hour forecast cycle."""
    return await ingest_aemet_station_observations()


async def run_metno_cycle() -> dict:
    """Acquire each MET Norway request only after its persisted provider cooldown expires."""
    started = _now()

    async def acquire_resort(resort: str) -> dict[str, Any]:
        source = f"metno_locationforecast_{resort}"
        try:
            previous = continuous_store.get(source, allow_last_success=True)
            previous_extra = (previous or {}).get("extra") or {}
            previous_source_url = (previous or {}).get("source_url")
            claimed = continuous_store.claim_request(
                source,
                interval_seconds=METNO_INTERVAL,
                source_url=previous_source_url,
                extra={
                    "request_started_at": started.isoformat(),
                    "provider_minimum_interval_seconds": 3 * 60 * 60,
                },
            )
        except Exception as exc:
            logger.warning("metno_cooldown_state_unavailable resort=%s error=%s", resort, type(exc).__name__)
            return {"resort": resort, "status": "SKIPPED_COOLDOWN_STATE_UNAVAILABLE",
                    "error": type(exc).__name__}

        if not claimed:
            try:
                current = continuous_store.get(source, allow_last_success=True) or previous or {}
                raw_fetched_at = current.get("fetched_at")
                fetched_at = datetime.fromisoformat(str(raw_fetched_at).replace("Z", "+00:00"))
                if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
                    raise ValueError("timezone_required")
            except Exception as exc:
                logger.warning("metno_cooldown_timestamp_unavailable resort=%s error=%s", resort, type(exc).__name__)
                return {"resort": resort, "status": "SKIPPED_COOLDOWN_STATE_UNAVAILABLE"}
            next_allowed_at = fetched_at + timedelta(seconds=METNO_INTERVAL)
            return {
                "resort": resort,
                "status": "SKIPPED_PROVIDER_INTERVAL",
                "last_request_at": fetched_at.isoformat(),
                "next_allowed_at": next_allowed_at.isoformat(),
            }

        try:
            result = await ingest_metno_forecast(resort)
        except Exception as exc:
            logger.exception("metno_resort_acquisition_failed resort=%s", resort)
            return {"resort": resort, "status": "ERROR", "error": type(exc).__name__}
        if result.get("status") == "NO_NEW_SCENE":
            cached_payload = (previous or {}).get("payload") or (previous or {}).get("last_success_payload")
            if cached_payload is not None:
                continuous_store.put(
                    source, cached_payload, status="NO_NEW_SCENE",
                    source_url=previous_source_url, extra=previous_extra,
                )
        return {"resort": resort, **result}

    async with _metno_cycle_lock:
        labelled = await asyncio.gather(*(acquire_resort(resort) for resort in ("formigal", "panticosa")))
    return {"started_at": started, "finished_at": _now(), "results": labelled}


async def _worker_loop() -> None:
    last_weather = 0.0
    last_observation = 0.0
    last_satellite = 0.0
    last_metno = time.monotonic() - METNO_INTERVAL
    # Startup grace period avoids coupling application readiness to remote providers.
    if _stop_event is not None:
        try:
            await asyncio.wait_for(_stop_event.wait(), timeout=60.0)
        except asyncio.TimeoutError:
            pass
    while _stop_event is not None and not _stop_event.is_set():
        now = time.monotonic()
        metno_due = now - last_metno >= METNO_INTERVAL
        weather_due = now - last_weather >= WEATHER_INTERVAL
        observation_due = now - last_observation >= OBSERVATION_INTERVAL
        if metno_due:
            try:
                await run_metno_cycle()
                last_metno = time.monotonic()
            except Exception:
                logger.exception("metno_ingestion_cycle_unexpected_failure")
        if weather_due:
            include_satellite = now - last_satellite >= SATELLITE_INTERVAL
            try:
                await run_mvp_ingestion_cycle(include_satellite=include_satellite)
                last_weather = now
                last_observation = now
                if include_satellite:
                    last_satellite = now
            except Exception:
                logger.exception("ingestion_cycle_unexpected_failure")
        elif observation_due:
            try:
                await run_hourly_observation_cycle()
                last_observation = now
            except Exception:
                logger.exception("hourly_aemet_observation_cycle_unexpected_failure")
        try:
            await asyncio.wait_for(_stop_event.wait(), timeout=60.0)
        except asyncio.TimeoutError:
            pass


async def start_scheduler() -> None:
    global _worker_task, _stop_event
    if os.getenv("INGESTION_SCHEDULER_ENABLED", "false").lower() not in {"1", "true", "yes", "on"}:
        logger.info("ingestion_scheduler_disabled")
        return
    if _worker_task is not None and not _worker_task.done():
        return
    _stop_event = asyncio.Event()
    _worker_task = asyncio.create_task(_worker_loop(), name="nivo-official-ingestion")


async def stop_scheduler() -> None:
    global _worker_task, _stop_event
    if _stop_event is not None:
        _stop_event.set()
    if _worker_task is not None:
        try:
            await asyncio.wait_for(_worker_task, timeout=5.0)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            _worker_task.cancel()
    _worker_task = None
    _stop_event = None


def _authorized(authorization: str | None) -> bool:
    token = os.getenv("INGESTION_ADMIN_TOKEN", "").strip()
    if len(token) < 32 or not authorization:
        return False
    scheme, separator, supplied = authorization.partition(" ")
    return bool(
        scheme.lower() == "bearer"
        and separator
        and supplied.strip()
        and hmac.compare_digest(supplied.strip(), token)
    )


@router.get("/status")
async def ingestion_status():
    # Report NWP persistence from PostgreSQL itself, not only in-memory scheduler state.
    nwp_status = await nwp_persistence_status()
    return {"scheduler_enabled": os.getenv("INGESTION_SCHEDULER_ENABLED", "false").lower() in {"1", "true", "yes", "on"},
            "interval_seconds": {"observations": OBSERVATION_INTERVAL, "weather": WEATHER_INTERVAL, "satellite": SATELLITE_INTERVAL, "metno": METNO_INTERVAL},
            "sources": _snapshot_status(),
            "nwp_persistence": nwp_status,
            "aemet_api_key_configured": bool(os.getenv("AEMET_API_KEY")),
            "saih_feed_configured": bool(SAIH_URL),
            "ecmwf_open_data_enabled": os.getenv("ECMWF_OPEN_DATA_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
            "gfs_stratosphere_enabled": os.getenv("GFS_STRATOSPHERE_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}}


@router.post("/run")
async def ingestion_run(authorization: str | None = Header(default=None)):
    if not _authorized(authorization):
        raise HTTPException(status_code=403, detail="Ingestion trigger is disabled or unauthorized.")
    return await run_mvp_ingestion_cycle(include_satellite=True)
