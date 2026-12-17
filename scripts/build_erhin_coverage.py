#!/usr/bin/env python3
"""Derive data/erhin_historical_coverage.json from the acquisition manifest (deterministic)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import erhin_historical_acquisition as acq  # noqa: E402

manifest = json.loads((ROOT / "data/erhin_historical_acquisition_manifest.json").read_text())
cov = acq.build_coverage(manifest)
cov["derived_from_manifest_generated_at"] = manifest["generated_at"]
(ROOT / "data/erhin_historical_coverage.json").write_text(json.dumps(cov, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
print(json.dumps(cov, indent=1, ensure_ascii=False)[:3500])
