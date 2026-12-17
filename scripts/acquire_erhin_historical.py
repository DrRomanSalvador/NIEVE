#!/usr/bin/env python3
"""Acquire public MITECO/ERHIN documents into data/raw/erhin (git-ignored) and write a manifest.

Usage: python scripts/acquire_erhin_historical.py [--out data/erhin_historical_acquisition_manifest.json]
Idempotent: files already present with a recorded hash are re-hashed, not re-downloaded, unless --refresh.
Honours robots.txt (fail-closed) and Crawl-delay (>=10 s on www.miteco.gob.es).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import erhin_historical_acquisition as acq  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "data/erhin_historical_acquisition_manifest.json"))
    ap.add_argument("--raw-dir", default=str(ROOT / "data/raw/erhin"))
    ap.add_argument("--max-pages", type=int, default=40)
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    raw = Path(args.raw_dir)
    raw.mkdir(parents=True, exist_ok=True)
    client = httpx.Client(headers={"User-Agent": acq.USER_AGENT}, timeout=httpx.Timeout(30.0, connect=10.0),
                          follow_redirects=False)

    def fetch_text(url):
        r = client.get(url)
        return r.status_code, r.text

    robots = acq.RobotsGate(fetch_text)
    last = 0.0
    entries: list[dict] = []
    pages_seen: set[str] = set()
    queue: list[tuple[str, str | None]] = [(u, None) for u in acq.SEED_PAGES]
    docs: dict[str, str] = {}

    def polite(url):
        nonlocal last
        last = acq.sleep_for_delay(robots.crawl_delay(urlparse(url).hostname or ""), last)

    while queue and len(pages_seen) < args.max_pages:
        url, parent = queue.pop(0)
        if url in pages_seen:
            continue
        pages_seen.add(url)
        ok, why = robots.check(url)
        now = acq.utc_now()
        if not ok:
            entries.append(acq.manifest_entry(url=url, status="BLOCKED", retrieved_at=now, blocker=why, discovered_from=parent))
            continue
        pname = "page_" + acq.sha256_hex(url.encode())[:12] + ".html"
        if (raw / pname).exists() and not args.refresh:
            body = (raw / pname).read_bytes()  # idempotent resume: reuse stored immutable raw
            for link in acq.extract_links(body.decode("utf-8", "replace"), url):
                if acq.is_document_url(link):
                    docs.setdefault(link, url)
                elif acq.is_catalog_page(link) and link not in pages_seen:
                    queue.append((link, url))
            e = acq.manifest_entry(url=url, status="ACQUIRED", retrieved_at=acq.utc_now(), payload=body,
                                   content_type="text/html", http_status=200, discovered_from=parent,
                                   local_path=f"raw/erhin/{pname}")
            e["evidence_category"] = "CATALOG_PAGE"
            e["retrieved_at"] = acq.mtime_utc(raw / pname)
            entries.append(e)
            continue
        polite(url)
        try:
            r = client.get(url)
        except httpx.HTTPError as exc:
            entries.append(acq.manifest_entry(url=url, status="FAILED", retrieved_at=acq.utc_now(),
                                              blocker=f"{type(exc).__name__}: {exc}", discovered_from=parent))
            continue
        body = r.content[: acq.MAX_PAGE_BYTES]
        if r.status_code != 200:
            entries.append(acq.manifest_entry(url=url, status="FAILED", retrieved_at=acq.utc_now(),
                                              http_status=r.status_code, blocker=f"HTTP {r.status_code}", discovered_from=parent))
            continue
        name = "page_" + acq.sha256_hex(url.encode())[:12] + ".html"
        (raw / name).write_bytes(body)
        e = acq.manifest_entry(url=url, status="ACQUIRED", retrieved_at=acq.utc_now(), payload=body,
                               content_type=r.headers.get("content-type"), http_status=200,
                               discovered_from=parent, local_path=f"raw/erhin/{name}")
        e["evidence_category"] = "CATALOG_PAGE"
        entries.append(e)
        for link in acq.extract_links(body.decode("utf-8", "replace"), url):
            if acq.is_document_url(link):
                docs.setdefault(link, url)
            elif acq.is_catalog_page(link) and link not in pages_seen:
                queue.append((link, url))

    for url, parent in sorted(docs.items()):
        ok, why = robots.check(url)
        if not ok:
            entries.append(acq.manifest_entry(url=url, status="BLOCKED", retrieved_at=acq.utc_now(), blocker=why, discovered_from=parent))
            continue
        fname = acq.sha256_hex(url.encode())[:10] + "_" + Path(unquote(urlparse(url).path)).name.replace(" ", "_")
        if urlparse(url).query:
            fname = acq.sha256_hex(url.encode())[:10] + "_" + unquote(urlparse(url).query.split("=")[-1])
        if (raw / fname).exists() and not args.refresh:
            data = (raw / fname).read_bytes()
            e = acq.manifest_entry(url=url, status="ACQUIRED", retrieved_at=acq.mtime_utc(raw / fname), payload=data,
                                   http_status=200, discovered_from=parent, local_path=f"raw/erhin/{fname}")
            entries.append(e)
            continue
        polite(url)
        try:
            with client.stream("GET", url) as r:
                if r.status_code != 200:
                    entries.append(acq.manifest_entry(url=url, status="FAILED", retrieved_at=acq.utc_now(), http_status=r.status_code,
                                                      blocker=f"HTTP {r.status_code}", discovered_from=parent))
                    continue
                buf = bytearray()
                for chunk in r.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > acq.MAX_DOC_BYTES:
                        break
                ctype = r.headers.get("content-type")
        except httpx.HTTPError as exc:
            entries.append(acq.manifest_entry(url=url, status="FAILED", retrieved_at=acq.utc_now(),
                                              blocker=f"{type(exc).__name__}: {exc}", discovered_from=parent))
            continue
        if len(buf) > acq.MAX_DOC_BYTES:
            entries.append(acq.manifest_entry(url=url, status="BLOCKED", retrieved_at=acq.utc_now(),
                                              blocker=f"OVERSIZE > {acq.MAX_DOC_BYTES} bytes (truncated, not stored)", discovered_from=parent))
            continue
        (raw / fname).write_bytes(bytes(buf))
        entries.append(acq.manifest_entry(url=url, status="ACQUIRED", retrieved_at=acq.utc_now(), payload=bytes(buf),
                                          content_type=ctype, http_status=200, discovered_from=parent,
                                          local_path=f"raw/erhin/{fname}"))

    for e in entries:
        if e["status"] == "ACQUIRED" and e["evidence_category"] != "CATALOG_PAGE" and e["local_path"]:
            e["parse_summary"] = acq.summarise_document((ROOT / "data" / e["local_path"]).read_bytes(), e["local_path"])
    entries.sort(key=lambda e: (e["evidence_category"], e["source_url"]))
    manifest = {"schema_version": acq.SCHEMA_VERSION, "generated_at": acq.utc_now(),
                "robots_policy": "fail-closed; Crawl-delay honoured; Disallow /*? honoured",
                "summary": acq.summarise(entries), "entries": entries}
    Path(args.out).write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(manifest["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
