#!/usr/bin/env python3
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT / p for p in ["README.md","docs/SALES_DECK_8_SLIDES.md","docs/ONE_PAGER_STATION_PILOT.md","docs/DEMO_SCRIPT_10_MIN.md","docs/TECHNICAL_BUYER_FAQ.md","docs/LEGAL_DISCLAIMER.md","docs/PILOT_AGREEMENT_DRAFT.md"]]
BANNED = re.compile(r"\b(?:predice|precis[oa]s?|precisión|validad[oa]s?|segur[oa]s?|garantiz(?:a|an|ado|ada)|mejora\s+decisiones|supera\s+a)\b",re.I)
NEGATION = re.compile(r"\b(?:no|nunca|sin|ni|tampoco|carece de|no está|no es|no ha|no se|no debe|no puede|no constituye|no garantiza|no dispone de|no consta|no hay)\b",re.I)
NUMERIC = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|€|USD|cm|mm|pistas|filas|tests|registros|miembros)\b",re.I)
CHECKS = {"periodo":re.compile(r"\b(?:periodo|durante|desde|hasta|entre|2026|UTC|fecha)\b",re.I),"métrica":re.compile(r"\b(?:métrica|estado|recuento|error|sesgo|completitud|tasa|acuerdo|duración|observaciones)\b",re.I),"intervalo":re.compile(r"\b(?:intervalo|entre|desde|hasta|P10|P90|mínimo|máximo)\b",re.I),"fuente":re.compile(r"\b(?:fuente|evidencia|CI|Railway|Open-Meteo|Aramón|backend/|GitHub|PostGIS)\b",re.I)}
def main():
    errors=[]
    for path in FILES:
        for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
            for m in BANNED.finditer(line):
                clause=line[:m.start()].rsplit(".",1)[-1]
                if not NEGATION.search(clause): errors.append(f"{path.relative_to(ROOT)}:{n}: unsupported term {m.group(0)}")
            for m in NUMERIC.finditer(line):
                missing=[name for name,rx in CHECKS.items() if not rx.search(line)]
                if missing: errors.append(f"{path.relative_to(ROOT)}:{n}: numeric claim missing {','.join(missing)}")
    if errors: print("\n".join(errors),file=sys.stderr); raise SystemExit(1)
    print(f"claim_lint=pass files={len(FILES)}")
if __name__ == "__main__": main()
