#!/usr/bin/env python3
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "config/protected_files.sha1"
CANONICAL = '''    canonical = json.dumps(
        {"coordinates": coordinates, "hourly": rows},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    if metadata.get("snapshot_sha256") != digest or metadata.get("snapshot_id") != digest[:24]:'''
def main():
    errors = []
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        expected, relative = line.split(maxsplit=1)
        actual = subprocess.check_output(["git","hash-object",relative],cwd=ROOT,text=True).strip()
        if actual != expected: errors.append(f"{relative}: golden Git blob hash mismatch")
    source = (ROOT / "backend/app/db.py").read_text(encoding="utf-8")
    if CANONICAL not in source: errors.append("canonical snapshot SHA-256 serialization or snapshot_id changed")
    if errors:
        print("\n".join(errors),file=sys.stderr); raise SystemExit(1)
    print("protected_files_guard=pass golden_git_blob_hashes=3 canonical_sha256=unchanged")
if __name__ == "__main__": main()
