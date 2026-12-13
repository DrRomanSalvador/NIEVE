#!/usr/bin/env python3
"""Recompute the release SHA-256 manifest after all CI artifacts are assembled."""
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "release"
if not root.is_dir():
    raise SystemExit("release directory missing")
manifest = root / "MANIFEST_RELEASE.sha256"
entries = []
for path in sorted(item for item in root.rglob("*") if item.is_file() and item != manifest):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    entries.append(f"{digest}  {path.relative_to(root).as_posix()}")
manifest.write_text("\n".join(entries) + "\n", encoding="utf-8")
print(f"release_manifest_files={len(entries)} sha256={hashlib.sha256(manifest.read_bytes()).hexdigest()}")
