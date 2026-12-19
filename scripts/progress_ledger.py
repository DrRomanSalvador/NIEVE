#!/usr/bin/env python3
"""Registro reproducible del estado observado del despliegue NIEVE.

Solo lectura sobre el servicio desplegado: consulta /api/health y anexa una
linea JSON a progress/ledger.jsonl. No escribe en base de datos, no modifica
produccion y no genera datos cuando la respuesta falta.

Etiquetas emitidas: VERIFICADO (respuesta HTTP real y JSON valido),
NO VALIDADO (respuesta no interpretable), AUSENTE (campo o servicio ausente).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_URL = "https://nieve-production.up.railway.app"
FIELDS = (
    "status",
    "mode",
    "model_version",
    "build_sha",
    "forecast_mode",
    "pistes_seeded",
    "commercial_forecast_configured",
    "ingestion_scheduler_enabled",
    "geoprocessing_api_enabled",
    "persistence_auto_init_enabled",
)
PERSISTENCE_FIELDS = ("state", "schema_ready")
LEDGER = Path(__file__).resolve().parents[1] / "progress" / "ledger.jsonl"


def _get(url: str, timeout: float) -> tuple[int, bytes]:
    request = urllib.request.Request(
        url,
        headers={"accept": "application/json", "user-agent": "nieve-progress-ledger/1"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.read()


def probe(base_url: str, timeout: float = 20.0) -> dict:
    url = base_url.rstrip("/") + "/api/health"
    entry = {
        "schema": "nieve.progress/1",
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "probe_url": url,
    }
    try:
        http_status, body = _get(url, timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        entry.update(
            {
                "label": "AUSENTE",
                "http_status": None,
                "error": f"{type(exc).__name__}: {exc}",
                "observed": {},
            }
        )
        return entry

    entry["http_status"] = http_status
    entry["body_sha256"] = hashlib.sha256(body).hexdigest()
    try:
        document = json.loads(body)
    except ValueError:
        entry.update({"label": "NO VALIDADO", "error": "respuesta no JSON", "observed": {}})
        return entry
    if not isinstance(document, dict):
        entry.update({"label": "NO VALIDADO", "error": "JSON no es objeto", "observed": {}})
        return entry

    entry["label"] = "VERIFICADO" if http_status == 200 else "NO VALIDADO"
    observed: dict[str, object] = {}
    for field in FIELDS:
        observed[field] = document.get(field, "AUSENTE")
    persistence = document.get("persistence")
    if isinstance(persistence, dict):
        for field in PERSISTENCE_FIELDS:
            observed[f"persistence.{field}"] = persistence.get(field, "AUSENTE")
    else:
        observed["persistence"] = "AUSENTE"
    entry["observed"] = observed
    return entry


def append(entry: dict, path: Path = LEDGER) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Registra el estado observado del despliegue NIEVE (solo lectura)."
    )
    parser.add_argument("--base-url", default=DEFAULT_URL)
    parser.add_argument(
        "--expected-sha",
        default=None,
        help="SHA de main esperado; si no coincide se marca DESFASE.",
    )
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--ledger", default=str(LEDGER))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    entry = probe(args.base_url, args.timeout)
    if args.expected_sha:
        observed_sha = entry.get("observed", {}).get("build_sha")
        entry["expected_build_sha"] = args.expected_sha
        entry["deploy_sync"] = "SINCRONIZADO" if observed_sha == args.expected_sha else "DESFASE"

    if args.dry_run:
        print(json.dumps(entry, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    append(entry, Path(args.ledger))
    print(
        json.dumps(
            {
                "label": entry.get("label"),
                "build_sha": entry.get("observed", {}).get("build_sha", "AUSENTE"),
                "deploy_sync": entry.get("deploy_sync", "AUSENTE"),
                "ledger": args.ledger,
            },
            ensure_ascii=False,
        )
    )
    return 0 if entry.get("label") == "VERIFICADO" else 1


if __name__ == "__main__":
    sys.exit(main())
