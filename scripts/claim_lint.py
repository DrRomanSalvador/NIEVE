#!/usr/bin/env python3
"""NIEVE claim/provenance guard and CI evidence-ledger generator.

The ledger records only checks executed by this process in the current GitHub
Actions run. It never fabricates production or scientific evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_ROOTS = (ROOT / "README.md", ROOT / "docs")

# Match complete words/phrases, including common inflections. In particular,
# "seguro" must not match "seguros" unless the plural is explicitly listed.
FORBIDDEN_RE = re.compile(
    r"(?<!\\w)(?:predice|predicen|predicho|preciso|precisa|precisos|precisas|"
    r"precisión|precision|validado|validada|validados|validadas|validar|valida|validan|"
    r"seguro|segura|seguros|seguras|garantiza|garantizan|garantizado|garantizada|"
    r"mejora decisiones|mejoran decisiones|mejoren decisiones|supera a|superan a)(?!\\w)",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(
    r"\\b(?:no|sin|nunca|tampoco|ni)\\b(?:[\\s\\S]{0,100})$",
    re.IGNORECASE,
)
PERFORMANCE_TERMS = re.compile(
    r"\\b(?:accuracy|precisión|precision|recall|brier|crps|mae|rmse|auc|"
    r"error absoluto|sesgo|bias|fiabilidad|calibración)\\b",
    re.IGNORECASE,
)
PERCENT = re.compile(r"\\b\\d+(?:[.,]\\d+)?\\s*%")
VERIFIED_MARKER = re.compile(r"\\[\\s*VERIFICADO\\s*\\]", re.IGNORECASE)
EVIDENCE_REFERENCE = re.compile(
    r"(?:\\[EVIDENCIA\\]|evidencia|fuente|run_id|\\bsha\\b|https?://|"
    r"(?:backend|frontend|database|docs|scripts|evidence)/[\\w./-]+)",
    re.IGNORECASE,
)
PROTECTED_GIT_BLOB_SHA1 = {
    "backend/app/engine.py": "3540efbad5c992733c12fb19633614d73fb8d624",
    "backend/app/snow_observations.py": "ec292fe44f3f9a982a5496ca1a55b32ace3cbd8a",
    "backend/app/catalog.py": "3865715cc8b0bbb55bada4967ff021a2a33c85b1",
}


def markdown_files() -> list[Path]:
    found = [path for path in DOC_ROOTS if path.is_file()]
    for root in DOC_ROOTS:
        if root.is_dir():
            found.extend(root.rglob("*.md"))
    return sorted(set(found))


def visible_markdown(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return re.sub(r"```.*?```|~~~.*?~~~", "", text, flags=re.DOTALL)


def _claim_matches(line: str) -> list[str]:
    """Return unqualified claim terms; questions and explicit negations are not claims."""
    matches: list[str] = []
    # A line may contain a question followed by an answer; evaluate each
    # sentence independently so the question mark does not mask the answer.
    for sentence in re.split(r"(?<=[.!?])\\s+", line):
        stripped = sentence.strip()
        if not stripped or "?" in stripped or stripped.startswith("¿"):
            continue
        lowered = stripped.lower()
        for match in FORBIDDEN_RE.finditer(lowered):
            prefix = lowered[:match.start()]
            if NEGATION_RE.search(prefix):
                continue
            matches.append(match.group(0))
    return matches


def claim_lint() -> list[str]:
    failures: list[str] = []
    for path in markdown_files():
        text = visible_markdown(path)
        for line_no, line in enumerate(text.splitlines(), start=1):
            for phrase in _claim_matches(line):
                failures.append(
                    f"{path.relative_to(ROOT)}:{line_no}: unqualified claim '{phrase}'"
                )
            if PERCENT.search(line) and PERFORMANCE_TERMS.search(line):
                sentence = line.lower()
                required = ("fuente", "period", "métrica", "intervalo")
                missing = [term for term in required if term not in sentence]
                if missing:
                    failures.append(
                        f"{path.relative_to(ROOT)}:{line_no}: performance percentage "
                        f"requires period, metric, interval and source; missing={','.join(missing)}"
                    )
    return failures


def provenance_lint() -> list[str]:
    failures: list[str] = []
    for path in markdown_files():
        lines = visible_markdown(path).splitlines()
        for line_no, line in enumerate(lines, start=1):
            markers = list(VERIFIED_MARKER.finditer(line))
            if not markers:
                continue
            # Evidence must be on the marker's line or immediately adjacent
            # line; ordinary prose mentioning the word VERIFICADO is not a
            # formal evidence assertion and is intentionally ignored.
            adjacent = line
            if line_no > 1:
                adjacent = lines[line_no - 2] + " " + adjacent
            if line_no < len(lines):
                adjacent = adjacent + " " + lines[line_no]
            if not EVIDENCE_REFERENCE.search(adjacent):
                failures.append(
                    f"{path.relative_to(ROOT)}:{line_no}: [VERIFICADO] without adjacent evidence reference"
                )
    return failures


def _self_test() -> None:
    cases = (
        ("¿Predice apertura o cierre de pistas?", []),
        ("No está validado científicamente.", []),
        ("No se ha medido que mejoren decisiones.", []),
        ("No garantizan precisión ni seguridad.", []),
        ("El sistema predice aperturas.", ["predice"]),
        ("El modelo está validado.", ["validado"]),
        ("Los seguros operativos no se integran.", []),
    )
    for sample, expected in cases:
        actual = _claim_matches(sample)
        if actual != expected:
            raise AssertionError(f"claim-lint self-test failed: {sample!r}: {actual!r}")
    if VERIFIED_MARKER.search("La palabra VERIFICADO aparece en prosa."):
        raise AssertionError("provenance marker must require square brackets")
    if not VERIFIED_MARKER.search("[VERIFICADO] resultado"):
        raise AssertionError("formal provenance marker was not detected")
    if EVIDENCE_REFERENCE.search("[VERIFICADO] evidencia: CI run_id 123"):
        pass
    else:
        raise AssertionError("evidence reference self-test failed")


def git_blob_sha1(path: Path) -> str:
    raw = path.read_bytes()
    payload = b"blob " + str(len(raw)).encode("ascii") + b"\\0" + raw
    return hashlib.sha1(payload).hexdigest()


def protected_guard() -> list[str]:
    failures = []
    for relative, expected in PROTECTED_GIT_BLOB_SHA1.items():
        path = ROOT / relative
        if not path.is_file():
            failures.append(f"{relative}: protected file missing")
            continue
        actual = git_blob_sha1(path)
        if actual != expected:
            failures.append(f"{relative}: golden Git blob SHA-1 mismatch ({actual})")
    return failures


def record_check(name: str, command: str, status: str, output: str) -> dict:
    sha = os.getenv("GITHUB_SHA", "LOCAL_UNBOUND")
    run_id = os.getenv("GITHUB_RUN_ID", "LOCAL_UNBOUND")
    timestamp = datetime.now(timezone.utc).isoformat()
    output_hash = hashlib.sha256(output.encode("utf-8")).hexdigest()
    return {
        "assertion": name,
        "status": status,
        "command": command,
        "run_id": run_id,
        "sha": sha,
        "timestamp_utc": timestamp,
        "output_sha256": output_hash,
    }


def write_ledger(records: list[dict]) -> None:
    evidence = ROOT / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    ledger = evidence / "LEDGER.jsonl"
    with ledger.open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\\n")
    report = evidence / "REPORT.md"
    lines = ["# Informe de gobernanza CI", "", f"SHA: {os.getenv('GITHUB_SHA', 'LOCAL_UNBOUND')}",
             f"Run: {os.getenv('GITHUB_RUN_ID', 'LOCAL_UNBOUND')}", "",
             "| Comprobación | Estado |", "|---|---|"]
    lines.extend(f"| {item['assertion']} | {item['status']} |" for item in records)
    report.write_text("\\n".join(lines) + "\\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-ledger", action="store_true")
    args = parser.parse_args()
    _self_test()
    checks = [
        ("claim_lint", "python scripts/claim_lint.py", claim_lint()),
        ("provenance_lint", "python scripts/claim_lint.py --provenance", provenance_lint()),
        ("protected_hash_guard", "python scripts/claim_lint.py --protected", protected_guard()),
    ]
    failures = []
    records = []
    for name, command, errors in checks:
        output = "\\n".join(errors) if errors else "PASS"
        status = "VERIFICADO" if not errors else "FAIL"
        print(f"{name}: {status}")
        if errors:
            failures.extend(errors)
            print(output, file=sys.stderr)
        records.append(record_check(name, command, status, output))
    if args.write_ledger:
        write_ledger(records)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
