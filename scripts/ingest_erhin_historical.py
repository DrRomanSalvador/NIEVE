#!/usr/bin/env python3
"""Load the ERHIN manifest into an ISOLATED PostgreSQL (tables must already exist via migration)."""
import hashlib, json, os, sys
from pathlib import Path
import psycopg
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import erhin_historical_ingest as ing  # noqa: E402

def main() -> int:
    url = os.environ.get("ERHIN_INGEST_DATABASE_URL")
    if not url:
        print("ERHIN_INGEST_DATABASE_URL required (isolated DB)", file=sys.stderr); return 2
    ing.assert_local(url, allow_remote=os.environ.get("ERHIN_INGEST_ALLOW_REMOTE") == "I_HAVE_A_BACKUP_AND_APPROVAL")
    manifest = json.loads((ROOT / "data/erhin_historical_acquisition_manifest.json").read_text())
    fpath = ROOT / "data/erhin_field_campaign_2013_2014.json"
    raw = fpath.read_bytes()
    with psycopg.connect(url) as con:
        print(ing.load(con, manifest, json.loads(raw), hashlib.sha256(raw).hexdigest(), field_size=len(raw),
                       field_retrieved_at=manifest["generated_at"]))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
