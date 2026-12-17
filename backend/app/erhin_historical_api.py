"""Read-only view over the committed ERHIN acquisition manifest and derived coverage."""
from __future__ import annotations

import json
import os
from pathlib import Path

_DEFAULT_DATA_DIR = next(
    (parent / "data" for parent in Path(__file__).resolve().parents if (parent / "data").is_dir()),
    Path(__file__).resolve().parents[2] / "data",
)
_DATA = Path(os.getenv("ERHIN_HISTORICAL_DATA_DIR", str(_DEFAULT_DATA_DIR))).resolve()
MANIFEST_PATH = Path(os.getenv("ERHIN_HISTORICAL_MANIFEST_PATH", str(_DATA / "erhin_historical_acquisition_manifest.json")))
COVERAGE_PATH = Path(os.getenv("ERHIN_HISTORICAL_COVERAGE_PATH", str(_DATA / "erhin_historical_coverage.json")))
MAX_LIMIT = 200
KNOWN_GAPS = (
    "ERHIN field campaigns before 2013-2014 and telenivometer series per station are not published as downloadable tables by MITECO pages reviewed.",
    "MITECO GIS downloads on gis.miteco.gob.es were not retrieved: robots.txt could not be verified (fail-closed).",
    "VAFN series PDFs (1987-2021) are image-only; no numeric series was extracted.",
    "Weekly ASTER report PDFs are archived with checksums but their numeric content is not parsed into series.",
)


def raw_archive_state(entries: list[dict]) -> dict:
    """Check local raw-file presence; a manifest alone is not a deployed archive."""
    data_root = _DATA.resolve()
    acquired = [
        item for item in entries
        if item.get("status") == "ACQUIRED" and item.get("local_path")
    ]
    present = 0
    for item in acquired:
        relative = Path(str(item["local_path"]))
        if relative.is_absolute() or ".." in relative.parts:
            continue
        path = (data_root / relative).resolve()
        try:
            path.relative_to(data_root)
        except ValueError:
            continue
        if path.is_file():
            present += 1
    expected = len(acquired)
    return {
        "status": "NO_RAW_FILES_EXPECTED" if expected == 0 else ("FILES_PRESENT" if present == expected else "MANIFEST_ONLY"),
        "expected_files": expected,
        "present_files": present,
        "missing_files": expected - present,
        "checksum_revalidated": False,
    }


def historical_coverage(*, category: str | None = None, status: str | None = None, limit: int = 50, offset: int = 0) -> dict:
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        coverage = json.loads(COVERAGE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"status": "UNAVAILABLE", "reason": "erhin_historical_manifest_missing_or_invalid", "entries": [], "known_gaps": list(KNOWN_GAPS)}
    limit = max(1, min(int(limit), MAX_LIMIT))
    offset = max(0, int(offset))
    entries = [e for e in manifest["entries"]
               if (category is None or e["evidence_category"] == category) and (status is None or e["status"] == status)]
    page = entries[offset: offset + limit]
    slim = [{k: e[k] for k in ("source_url", "evidence_category", "status", "blocker", "retrieved_at", "size_bytes", "sha256",
                               "period_hint_from_url", "licence", "schema_version")} for e in page]
    return {
        "status": "OK", "manifest_generated_at": manifest["generated_at"], "summary": manifest["summary"],
        "coverage": coverage, "known_gaps": list(KNOWN_GAPS),
        "pagination": {"total": len(entries), "offset": offset, "limit": limit, "truncated": offset + limit < len(entries)},
        "entries": slim,
        "raw_archive": raw_archive_state(manifest["entries"]),
        "semantics": "Counts are of acquired-document manifest entries, not proof that raw files are deployed. Modelled ASTER/VAFN output is not ground truth; inventories are not observations.",
    }
