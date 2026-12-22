from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "mvp" / "data" / "raw"
CURRENT = SOURCE / "current"
SNAPSHOTS = SOURCE / "snapshots"
SITE = ROOT / "site"
CONTRACTS = ("conditions", "forecast", "map", "history", "alerts", "comparison", "planner", "reliability")


def validate_contract_payloads(payloads: dict[str, dict]) -> dict[str, dict]:
    missing = set(CONTRACTS) - set(payloads)
    if missing:
        raise ValueError("missing_contracts: " + ", ".join(sorted(missing)))
    for name in CONTRACTS:
        payload = payloads[name]
        if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
            raise ValueError(f"invalid contract: {name}")
        if not payload.get("generated_at") or not payload.get("status"):
            raise ValueError(f"contract metadata missing: {name}")
    generations = {payloads[name]["generated_at"] for name in CONTRACTS}
    if len(generations) != 1:
        raise ValueError("contracts do not share one atomic refresh generation")
    return payloads


def publish_staging_directory(staging: Path, site: Path) -> None:
    """Replace the published directory and restore the previous one on failure."""
    backup = site.with_name(f".{site.name}.previous-{uuid.uuid4().hex}")
    had_previous = site.exists()
    if had_previous:
        site.replace(backup)
    try:
        staging.replace(site)
    except BaseException:
        if had_previous and backup.exists():
            backup.replace(site)
        raise
    if had_previous:
        shutil.rmtree(backup)


def main() -> None:
    if not (ROOT / "mvp" / "index.html").is_file():
        raise FileNotFoundError("mvp/index.html is missing")
    payloads = {}
    for name in CONTRACTS:
        source = CURRENT / f"{name}.json"
        if not source.is_file():
            raise FileNotFoundError(f"current contract missing: {name}")
        payload = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
            raise ValueError(f"invalid contract: {name}")
        if not payload.get("generated_at") or not payload.get("status"):
            raise ValueError(f"contract metadata missing: {name}")
        payloads[name] = payload
    validate_contract_payloads(payloads)

    staging = ROOT / ".site-staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "data" / "current").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "mvp" / "index.html", staging / "index.html")
    for name, payload in payloads.items():
        (staging / "data" / "current" / f"{name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + chr(10),
            encoding="utf-8",
        )
    if SNAPSHOTS.is_dir():
        shutil.copytree(SNAPSHOTS, staging / "data" / "snapshots", dirs_exist_ok=True)

    publish_staging_directory(staging, SITE)
    print(f"Built static NIEVE site with {len(CONTRACTS)} validated contracts.")


if __name__ == "__main__":
    main()
