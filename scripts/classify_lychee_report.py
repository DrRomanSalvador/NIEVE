#!/usr/bin/env python3
"""Classify Lychee HTTP 503 results as unverified, never as valid."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ACCEPTED_RECHECK_STATUSES = {200, 206, 301, 302, 403, 429}
BACKOFF_SECONDS = (1, 2, 4)


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _http_code(item: dict) -> int | None:
    code = item.get("code")
    if isinstance(code, int):
        return code
    status = str(item.get("status", ""))
    match = re.search(r"(?<!\d)(\d{3})(?!\d)", status)
    return int(match.group(1)) if match else None


def _url(item: dict) -> str:
    return str(item.get("uri") or item.get("url") or "")


def _probe(url: str, timeout: int = 15) -> int | None:
    request = Request(url, method="HEAD", headers={"User-Agent": "NivoFusion-Pyrenees-link-audit/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return int(response.status)
    except HTTPError as exc:
        return int(exc.code)
    except (URLError, TimeoutError, OSError):
        return None


def _retry_503(url: str, probe=_probe, sleep=time.sleep, timestamp=_timestamp) -> list[dict]:
    attempts = []
    for attempt, delay in enumerate(BACKOFF_SECONDS, start=1):
        sleep(delay)
        status = probe(url)
        attempts.append({"attempt": attempt, "wait_seconds": delay, "http_status": status, "observed_at": timestamp()})
        if status is not None and status != 503:
            break
    return attempts


def classify_report(report: dict, probe=_probe, sleep=time.sleep, timestamp=_timestamp) -> tuple[list[dict], list[dict]]:
    if not isinstance(report, dict):
        raise ValueError("Lychee JSON root must be an object")
    failures = report.get("failures")
    if not isinstance(failures, list):
        raise ValueError("Lychee JSON must contain a failures array")
    stats = report.get("stats") or {}
    if not failures and isinstance(stats, dict) and int(stats.get("errors", 0) or 0) > 0:
        raise ValueError("Lychee reports errors but supplied no failure records")

    unverified, fatal = [], []
    for failure in failures:
        if not isinstance(failure, dict):
            fatal.append({"failure": failure, "reason": "malformed_failure_record"})
            continue
        url, code = _url(failure), _http_code(failure)
        if code == 503 and url.lower().startswith(("http://", "https://")):
            retries = _retry_503(url, probe=probe, sleep=sleep, timestamp=timestamp)
            final_status = retries[-1]["http_status"] if retries else 503
            if final_status is not None and final_status not in ACCEPTED_RECHECK_STATUSES and final_status != 503:
                fatal.append({"url": url, "initial_http_status": 503, "retry_http_status": final_status,
                              "source": failure.get("source"), "reason": "retry_returned_a_non_accepted_http_status"})
                continue
            unverified.append({"classification": "AUSENTE / NO VERIFICADO", "url": url, "initial_http_status": 503,
                               "observed_at": timestamp(),
                               "retry_policy": {"max_retries": 3, "backoff_seconds": list(BACKOFF_SECONDS)},
                               "retry_results": retries, "source": failure.get("source"),
                               "note": "A 503 is never counted as a valid link, even if a later retry succeeds."})
        else:
            fatal.append({"url": url, "http_status": code, "source": failure.get("source"),
                          "reason": failure.get("status", "link_check_failure")})
    return unverified, fatal


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.input.read_text(encoding="utf-8"))
    unverified, fatal = classify_report(report)
    output = {"generated_at": _timestamp(), "unverified_external_503": unverified, "fatal_failures": fatal,
              "summary": {"unverified_503": len(unverified), "fatal_failures": len(fatal), "http_503_counted_as_valid": 0}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output["summary"], ensure_ascii=False, sort_keys=True))
    return 1 if fatal else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"lychee_report_invalid: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
