#!/usr/bin/env python3
"""Classify transient external-link failures as NO VERIFICADO, never as valid."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ACCEPTED_RECHECK_STATUSES = {200, 206, 301, 302, 403, 429}
TRANSIENT_HTTP_STATUSES = {500, 502, 503, 504}
ACCESS_OR_PARAMETER_STATUSES = {400, 401, 403}
TLS_UNVERIFIED_MARKERS = ("ssl certificate not trusted", "invalid peer certificate", "unknownissuer", "certificate verify failed")
BACKOFF_SECONDS = (1, 2, 4)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def probe(url: str, timeout: int = 15) -> int | None:
    request = Request(url, method="GET", headers={
        "User-Agent": "NivoFusion-Pyrenees-link-audit/1.0",
        "Range": "bytes=0-0",
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            response.read(1)
            return int(response.status)
    except HTTPError as exc:
        return int(exc.code)
    except (URLError, TimeoutError, OSError):
        return None


def retry_transient(url: str, request=probe, sleep=time.sleep, clock=utc_now) -> list[dict]:
    """Retry transient HTTP failures/timeouts; recovery never erases initial uncertainty."""
    attempts = []
    for attempt, delay in enumerate(BACKOFF_SECONDS, start=1):
        sleep(delay)
        status = request(url)
        attempts.append({
            "attempt": attempt,
            "wait_seconds": delay,
            "http_status": status,
            "observed_at": clock(),
        })
        if status is not None and status not in TRANSIENT_HTTP_STATUSES:
            break
    return attempts


# Compatibility for callers and reports that previously used the 503-specific name.
retry_503 = retry_transient


def status_code(item: dict) -> int | None:
    status = item.get("status")
    code = status.get("code") if isinstance(status, dict) else item.get("code")
    return code if isinstance(code, int) else None


def source_location(path: str, item: dict) -> str:
    span = item.get("span") or {}
    if span.get("line") is not None:
        return f"{path}:{span.get('line')}:{span.get('column', 0)}"
    return path


def classify(report: dict, request=probe, sleep=time.sleep, clock=utc_now):
    if not isinstance(report, dict):
        raise ValueError("Lychee JSON root must be an object")
    total = report.get("total")
    if not isinstance(total, int) or total <= 0:
        raise ValueError(f"Lychee checked no links (total={total!r}); refusing to pass")
    error_map = report.get("error_map")
    timeout_map = report.get("timeout_map") or {}
    if not isinstance(error_map, dict) or not isinstance(timeout_map, dict):
        raise ValueError("Lychee JSON must contain error_map and timeout_map objects")

    unverified_by_url: dict[str, dict] = {}
    fatal: list[dict] = []

    def add_unverified(url: str, path: str, item: dict, initial_status: int | None, reason: str) -> None:
        record = unverified_by_url.setdefault(url, {
            "classification": "AUSENTE / NO VERIFICADO",
            "url": url,
            "initial_http_status": initial_status,
            "initial_reason": reason,
            "observed_at": clock(),
            "sources": [],
            "occurrences": 0,
            "retry_policy": {
                "method": "GET",
                "range": "bytes=0-0",
                "max_retries": 3,
                "backoff_seconds": list(BACKOFF_SECONDS),
            },
            "retry_results": [],
            "note": "The initial failure is never counted as a valid link, even if a retry succeeds.",
        })
        record["occurrences"] += 1
        location = source_location(path, item)
        if location not in record["sources"]:
            record["sources"].append(location)

    for path, items in error_map.items():
        if not isinstance(items, list):
            fatal.append({"source": path, "reason": "malformed_error_map"})
            continue
        for item in items:
            if not isinstance(item, dict):
                fatal.append({"source": path, "reason": "malformed_error_record"})
                continue
            url = str(item.get("url") or "")
            code = status_code(item)
            status = item.get("status")
            description = status.get("text") if isinstance(status, dict) else status
            description_text = str(description or "").lower()
            transient_network = code in (None, 0) and any(marker in description_text for marker in (
                "network error", "connection reset", "connection aborted",
                "temporary failure", "name or service not known", "timed out",
                "connection refused",
            ))
            tls_unverified = any(marker in description_text for marker in TLS_UNVERIFIED_MARKERS)
            parsed = urlparse(url)
            if (code in TRANSIENT_HTTP_STATUSES or code in ACCESS_OR_PARAMETER_STATUSES or transient_network or tls_unverified) and parsed.scheme in ("http", "https") and parsed.netloc:
                reason = f"HTTP_{code}" if code in TRANSIENT_HTTP_STATUSES | ACCESS_OR_PARAMETER_STATUSES else ("TLS_UNVERIFIED" if tls_unverified else "NETWORK_ERROR")
                add_unverified(url, path, item, code, reason)
            else:
                fatal.append({
                    "source": source_location(path, item),
                    "url": url or None,
                    "http_status": code,
                    "reason": description or "link_check_failure",
                })

    for path, items in timeout_map.items():
        if not isinstance(items, list):
            fatal.append({"source": path, "reason": "malformed_timeout_map"})
            continue
        for item in items:
            if not isinstance(item, dict):
                fatal.append({"source": path, "reason": "malformed_timeout_record"})
                continue
            url = str(item.get("url") or "")
            parsed = urlparse(url)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                add_unverified(url, path, item, None, "NETWORK_TIMEOUT")
            else:
                fatal.append({
                    "source": source_location(path, item),
                    "url": url or None,
                    "http_status": None,
                    "reason": "timeout",
                })

    unverified = []
    for url, record in unverified_by_url.items():
        attempts = retry_transient(url, request=request, sleep=sleep, clock=clock)
        final_status = attempts[-1]["http_status"] if attempts else None
        if final_status is not None and final_status not in ACCEPTED_RECHECK_STATUSES | TRANSIENT_HTTP_STATUSES | ACCESS_OR_PARAMETER_STATUSES:
            fatal.append({
                "url": url,
                "sources": record["sources"],
                "initial_http_status": record["initial_http_status"],
                "retry_http_status": final_status,
                "reason": "retry_returned_a_non_accepted_http_status",
            })
            continue
        record["retry_results"] = attempts
        unverified.append(record)
    return unverified, fatal


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: classify_lychee_report.py REPORT.json OUTPUT.md")
    report_path, output_path = map(Path, sys.argv[1:])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    unverified, fatal = classify(report)
    checked_at = utc_now()
    lines = [
        "# Lychee — URLs externas NO VERIFICADO",
        "",
        f"Fecha de comprobación UTC: {checked_at}",
        f"Enlaces comprobados: {report['total']}",
        "HTTP 5xx transitorio o timeout inicial nunca se contabiliza como enlace válido. "
        "Se ejecutan hasta 3 reintentos GET con backoff 1/2/4 s.",
        "",
    ]
    if unverified:
        for item in unverified:
            initial = f"HTTP {item['initial_http_status']}" if item["initial_http_status"] is not None else "sin respuesta"
            lines.extend([
                f"- NO_VERIFICADO — {item['url']}",
                f"  - Fallo inicial: {initial} ({item['initial_reason']})",
                f"  - Ocurrencias: {item['occurrences']}",
                f"  - Fuentes: {', '.join(item['sources'])}",
            ])
            for attempt in item["retry_results"]:
                code = attempt["http_status"] if attempt["http_status"] is not None else "sin respuesta"
                lines.append(
                    f"  - Reintento {attempt['attempt']} tras {attempt['wait_seconds']} s: "
                    f"HTTP {code} ({attempt['observed_at']})"
                )
    else:
        lines.append("No se detectaron fallos transitorios externos.")
    if fatal:
        lines.extend(["", "## Errores que hacen fallar el job", ""])
        lines.extend(f"- {item}" for item in fatal)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"lychee_external_unverified={len(unverified)}")
    print(f"lychee_broken_links={len(fatal)}")
    return 1 if fatal else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"lychee_report_invalid: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
