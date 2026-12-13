#!/usr/bin/env python3
"""Validate that FAQ evidence markers point to identifiable source records."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "evidence/LEDGER.jsonl"
FAQ = ROOT / "docs/TECHNICAL_BUYER_FAQ.md"

SOURCE = re.compile(
    r"(?:"
    r"(?:backend|frontend|docs|\.github)/[A-Za-z0-9_./-]+"
    r"|https?://[^\s;]+"
    r"|\bCI\s+run\s+#?\d+\b"
    r"|\blogs?\s+de\s+(?:producción|Railway)\b"
    r"|\bhistorial\s+de\s+Actions\b"
    r")",
    re.IGNORECASE,
)


def main() -> None:
    entries = [
        json.loads(line)
        for line in LEDGER.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids = {item["claim_id"] for item in entries}
    if len(ids) != len(entries) or not entries:
        raise SystemExit("ledger IDs duplicate or ledger empty")

    errors = []
    for line_number, line in enumerate(
        FAQ.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if "[EVIDENCIA]" in line and not SOURCE.search(line):
            errors.append(
                f"FAQ:{line_number}: evidence marker without an identifiable "
                "source path, URL, CI run, or production log reference"
            )
        match = re.search(r"\[VERIFICADO:([^\]]+)\]", line)
        if match and match.group(1).strip() not in ids:
            errors.append(f"FAQ:{line_number}: unknown ledger ID")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print(f"provenance_lint=pass ledger_entries={len(entries)}")


if __name__ == "__main__":
    main()
