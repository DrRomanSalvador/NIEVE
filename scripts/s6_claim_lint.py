#!/usr/bin/env python3
"""S6 user-facing claim and piste-state vocabulary guard."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "frontend/index.html",
    ROOT / "frontend/app.js",
    ROOT / "frontend/pwa.js",
    ROOT / "frontend/site/index.html",
    ROOT / "frontend/site/site.js",
    ROOT / "docs/guide/es/README.md",
    ROOT / "docs/guide/en/README.md",
    ROOT / "docs/guide/fr/README.md",
    ROOT / "docs/legal/DRAFT_REVIEW_REQUIRED.md",
]
BANNED = re.compile(
    r"\b(?:predice|precis[oa]s?|validado|validada|validados|validadas|"
    r"seguro|segura|seguros|seguras|garantiza|garantizan|garantizado|"
    r"mejora\s+decisiones|supera\s+a|abierto|abierta|abiertos|abiertas|"
    r"cerrado|cerrada|cerrados|cerradas)\b",
    re.IGNORECASE,
)
REQUIRED = "Sector que podría requerir revisión"


def main() -> None:
    errors = []
    for path in FILES:
        if not path.is_file():
            errors.append(f"missing user-facing file: {path.relative_to(ROOT)}")
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = BANNED.search(line)
            if match:
                errors.append(f"{path.relative_to(ROOT)}:{line_no}: prohibited wording {match.group(0)!r}")
    app = (ROOT / "frontend/app.js").read_text(encoding="utf-8")
    if REQUIRED not in app:
        errors.append("screening output must use the sector review wording")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print(f"s6_claim_lint=pass files={len(FILES)}")


if __name__ == "__main__":
    main()
