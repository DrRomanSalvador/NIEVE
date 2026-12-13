#!/usr/bin/env python3
import argparse, hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "release" / "evidence-report.md")
    args = parser.parse_args()
    entries = []
    for n, line in enumerate((ROOT / "evidence/LEDGER.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        item = json.loads(line)
        required = ("claim_id","status","claim","source","run_id","sha","timestamp","output_excerpt","output_sha256")
        missing = [key for key in required if not item.get(key)]
        if missing: raise ValueError(f"line {n}: missing {missing}")
        if item["status"] != "VERIFICADO": raise ValueError(f"line {n}: invalid status")
        digest = hashlib.sha256(item["output_excerpt"].encode("utf-8")).hexdigest()
        if digest != item["output_sha256"]: raise ValueError(f"line {n}: output hash mismatch")
        entries.append(item)
    if not entries: raise ValueError("evidence ledger is empty")
    lines = ["# Informe de evidencia generado desde evidence/LEDGER.jsonl","",f"Entradas verificadas: {len(entries)}",""]
    for item in entries:
        lines.extend([f"## {item['claim_id']}",f"- Estado: {item['status']}",f"- Afirmación: {item['claim']}",f"- Fuente: {item['source']}",f"- Run ID: {item['run_id']}",f"- SHA: {item['sha']}",f"- Timestamp: {item['timestamp']}",f"- SHA-256 de salida: {item['output_sha256']}",""])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(f"ledger_entries={len(entries)} report={args.output}")
if __name__ == "__main__": main()
