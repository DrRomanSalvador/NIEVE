"""Audit of the official MITECO ERHIN inventory downloads (read-only, no access-control bypass).

For each ZIP URL: HTTP status, content type, size, SHA-256, ZIP integrity. If the
server answers with an HTML gate (e.g. ALTCHA proof-of-work form) the result is
recorded as DOWNLOAD_GATED and no attempt is made to solve it. The public OGC WFS
of the same publisher is read for the point inventory as a documented alternative.
The inventory is a location list, NOT an observation series.

Usage: python -m scripts.independent_backtest.audit_erhin_sources --out-dir DIR
"""
from __future__ import annotations

import argparse
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .joins import geodesic_m
from .schema import sha256_bytes

ZIPS = [
    ("pertigas_peninsula_etrs89.zip", "SHP snow stakes ETRS89"),
    ("gml-pertigas_erhin.zip", "GML snow stakes"),
    ("telenivometros_etrs89.zip", "SHP telenivometers ETRS89"),
    ("gml-telenivometros_erhin.zip", "GML telenivometers"),
]
ZIP_URL = "https://gis.miteco.gob.es/descargas/app/DescargaFichero?f={}"
WFS = "https://gis.miteco.gob.es/geoserver/agua/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=agua:{}&outputFormat=application/json"
LAYERS = {"Pertigas_Erhin": "snow_stakes", "Telenivometros_Erhin": "telenivometers"}
DESCRIPTION_URL = "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html"
LICENSE = ("MITECO cartography: free reuse with attribution '© Ministerio para la Transición Ecológica y el Reto Demográfico' "
           "(as stated by the repository source registry; the licence text on the description page was not re-verified in this run). "
           "No licence is claimed for measurement series.")
# Approximate resort reference points (WGS84), used only to report inventory coverage radius.
RESORTS = {"Formigal": (42.7728, -0.3606), "Panticosa": (42.7366, -0.2618)}
UA = "NIEVE-independent-backtest-audit/1.0 (read-only; contact repo owner)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def audit_zip(client: httpx.Client, name: str, label: str) -> dict:
    url = ZIP_URL.format(name)
    rec = {"file": name, "label": label, "url": url, "retrieved_at_utc": _now()}
    try:
        r = client.get(url)
    except httpx.HTTPError as exc:
        rec.update(status="DOWNLOAD_ERROR", error=f"{type(exc).__name__}: {exc}")
        return rec
    body = r.content
    rec.update(http_status=r.status_code, content_type=r.headers.get("content-type"), size_bytes=len(body), sha256=sha256_bytes(body))
    is_zip = body[:4] == b"PK\x03\x04"
    rec["is_zip_magic"] = is_zip
    if is_zip:
        try:
            z = zipfile.ZipFile(io.BytesIO(body))
            rec["zip_testzip_bad_member"] = z.testzip()
            rec["members"] = z.namelist()
            rec["status"] = "OK" if rec["zip_testzip_bad_member"] is None else "ZIP_CORRUPT"
        except zipfile.BadZipFile as exc:
            rec.update(status="ZIP_CORRUPT", error=str(exc))
    else:
        text = body.decode("utf-8", "replace")
        gated = "altcha" in text.lower()
        rec["status"] = "DOWNLOAD_GATED" if gated else "NOT_A_ZIP"
        rec["error"] = ("HTTP %s text/html page with ALTCHA proof-of-work widget instead of ZIP; not solved, access control respected"
                        % r.status_code) if gated else "response body is not a ZIP archive"
    return rec


def audit_layer(client: httpx.Client, layer: str, out_dir: Path) -> dict:
    url = WFS.format(layer)
    rec = {"layer": layer, "role": LAYERS[layer], "url": url, "retrieved_at_utc": _now()}
    try:
        r = client.get(url)
        r.raise_for_status()
    except httpx.HTTPError as exc:
        rec.update(status="WFS_ERROR", error=f"{type(exc).__name__}: {exc}")
        return rec
    raw = r.content
    raw_path = out_dir / f"erhin_{layer}_wfs.geojson"
    raw_path.write_bytes(raw)
    data = json.loads(raw)
    feats = data.get("features", [])
    crs = (data.get("crs") or {}).get("properties", {}).get("name")
    fields = sorted({k for f in feats for k in f.get("properties", {})})
    invalid = [f.get("id") for f in feats if not (f.get("geometry") and f["geometry"].get("type") == "Point"
               and len(f["geometry"]["coordinates"]) >= 2
               and -180 <= f["geometry"]["coordinates"][0] <= 180 and -90 <= f["geometry"]["coordinates"][1] <= 90)]
    ids = [f["properties"].get("numero") for f in feats]
    cov = {}
    for resort, (lat, lon) in RESORTS.items():
        near = []
        for f in feats:
            x, y = f["geometry"]["coordinates"][:2]
            d = geodesic_m(lat, lon, y, x)
            if d <= 15000:
                near.append({"numero": f["properties"].get("numero"), "nombre": f["properties"].get("nombre"),
                             "cota_m": f["properties"].get("cota"), "distance_km": round(d / 1000, 2)})
        cov[resort] = sorted(near, key=lambda n: n["distance_km"])
    rec.update(status="OK", http_status=r.status_code, content_type=r.headers.get("content-type"), size_bytes=len(raw),
               sha256=sha256_bytes(raw), saved_as=raw_path.name, crs=crs, n_features=len(feats), fields=fields,
               invalid_geometries=invalid, duplicate_station_numbers=sorted({i for i in ids if ids.count(i) > 1}),
               coverage_within_15km=cov, classification="STATION_LOCATION_INVENTORY_NOT_OBSERVATION_SERIES",
               qc="geometry is Point within lon/lat range; CRS declared by server as EPSG:4258 (ETRS89, geographic)")
    return rec


def robots_check(client: httpx.Client) -> dict:
    try:
        r = client.get("https://gis.miteco.gob.es/robots.txt")
        return {"status": "OK" if r.status_code == 200 else f"HTTP_{r.status_code}", "body_sha256": sha256_bytes(r.content)}
    except httpx.HTTPError as exc:
        return {"status": "UNVERIFIED", "error": f"{type(exc).__name__}: {exc}"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True, headers={"User-Agent": UA}) as c:
        report = {"audited_at_utc": _now(), "description_page": DESCRIPTION_URL, "license_note": LICENSE,
                  "robots_txt": robots_check(c), "zip_downloads": [audit_zip(c, n, l) for n, l in ZIPS],
                  "wfs_inventory": [audit_layer(c, l, out) for l in LAYERS]}
    ok_zip = sum(1 for z in report["zip_downloads"] if z["status"] == "OK")
    report["summary"] = {"zip_ok": ok_zip, "zip_total": len(ZIPS),
                         "observation_series_obtained": False,
                         "note": "Inventory gives station locations only. No snow-depth time series is contained in or implied by these files."}
    (out / "erhin_source_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
