#!/usr/bin/env python3
import json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/"evidence/LEDGER.jsonl"
FAQ=ROOT/"docs/TECHNICAL_BUYER_FAQ.md"
SOURCE=re.compile(r"(?:backend|frontend|docs|\.github)/[A-Za-z0-9_./-]+")
def main():
    entries=[json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    ids={x["claim_id"] for x in entries}
    if len(ids)!=len(entries) or not entries: raise SystemExit("ledger IDs duplicate or ledger empty")
    errors=[]
    for n,line in enumerate(FAQ.read_text(encoding="utf-8").splitlines(),1):
        if "[EVIDENCIA]" in line and not SOURCE.search(line): errors.append(f"FAQ:{n}: evidence without source path")
        match=re.search(r"\[VERIFICADO:([^\]]+)\]",line)
        if match and match.group(1).strip() not in ids: errors.append(f"FAQ:{n}: unknown ledger ID")
    if errors: print("\n".join(errors),file=sys.stderr); raise SystemExit(1)
    print(f"provenance_lint=pass ledger_entries={len(entries)}")
if __name__ == "__main__": main()
