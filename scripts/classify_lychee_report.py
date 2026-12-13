#!/usr/bin/env python3
"""Classify transient external HTTP 503s as unverified, never successful."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: classify_lychee_report.py REPORT.json OUTPUT.md")
    report_path, output_path = map(Path, sys.argv[1:])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or not isinstance(report.get("error_map"), dict):
        raise SystemExit("Lychee JSON report missing error_map; refusing to pass")

    checked_at = datetime.now(timezone.utc).isoformat()
    unverified: list[tuple[str, str, int, str]] = []
    failures: list[str] = []

    for source, items in report["error_map"].items():
        if not isinstance(items, list):
            failures.append(f"{source}: malformed error_map entry")
            continue
        for item in items:
            url = item.get("url") if isinstance(item, dict) else None
            status = item.get("status", {}) if isinstance(item, dict) else {}
            code = status.get("code") if isinstance(status, dict) else None
            description = status.get("text", "unknown error") if isinstance(status, dict) else "unknown error"
            parsed = urlparse(url or "")
            if code == 503 and parsed.scheme in ("http", "https") and parsed.netloc:
                unverified.append((source, url, code, description))
            else:
                failures.append(f"{source}: {url or '<missing URL>'} [{code or 'no HTTP status'}] {description}")

    for source, items in report.get("timeout_map", {}).items():
        for item in items:
            status = item.get("status", {})
            failures.append(f"{source}: {item.get('url', '<missing URL>')} [TIMEOUT] {status.get('text', 'timeout')}")

    lines = [
        "# Lychee — URLs externas NO_VERIFICADO",
        "",
        f"Fecha de comprobación UTC: {checked_at}",
        "Política aplicada: hasta 3 reintentos; espera mínima configurada de 2 segundos entre reintentos.",
        "Un HTTP 503 externo permanece NO_VERIFICADO y nunca se contabiliza como enlace válido.",
        "",
    ]
    if unverified:
        for source, url, code, description in unverified:
            lines.extend([
                f"- NO_VERIFICADO — {url}",
                f"  - Fuente: {source}",
                f"  - Código: HTTP {code} ({description})",
                f"  - Fecha: {checked_at}",
                "  - Reintentos: máximo 3; espera mínima 2 s entre intentos.",
            ])
    else:
        lines.append("No se detectaron respuestas HTTP 503 externas.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"lychee_external_503_unverified={len(unverified)}")
    print(f"lychee_broken_links={len(failures)}")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
