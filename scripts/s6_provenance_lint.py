#!/usr/bin/env python3
"""S6 provenance, attribution and no-CDN checks."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
errors = []
manifest = (ROOT / "data/MANIFEST.yaml").read_text(encoding="utf-8")
api = (ROOT / "backend/app/map_api.py").read_text(encoding="utf-8")
app = (ROOT / "frontend/app.js").read_text(encoding="utf-8")
index = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
site = (ROOT / "frontend/site/site.js").read_text(encoding="utf-8")
site_index = (ROOT / "frontend/site/index.html").read_text(encoding="utf-8")
pwa = (ROOT / "frontend/pwa.js").read_text(encoding="utf-8")
style = (ROOT / "frontend/style.css").read_text(encoding="utf-8")
notices = (ROOT / "frontend/vendor/THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")

for token in ("ODbL-1.0", "OpenStreetMap contributors", "public_osm_tile_servers_in_production: false", "acquisition_status: NOT_ACQUIRED", "bbox: null", "sha256: null"):
    if token not in manifest:
        errors.append(f"manifest missing: {token}")
for token in ("MODELADO", "SATELITE", "MEDIDA_ESTACION_PUBLICA", "MEDIDA_ESTACION_CLIENTE", "OSM", "FIXTURE"):
    if token not in index + app + manifest:
        errors.append(f"evidence class missing from visible contract: {token}")
for token in ('"provenance"', '"license"', '"fetched_at"', '"sha256"', '"geometry_status"', '"positional_accuracy_m"'):
    if token not in api:
        errors.append(f"map API provenance contract missing: {token}")
for token in ("attribution:", "license:", "disclaimer:", "exported_at"):
    if token not in app:
        errors.append(f"GeoJSON export missing metadata: {token}")
if "state.mapConfig?.disclaimer" not in app:
    errors.append("PNG export disclaimer missing")
if "Aviso:" not in site or "Disclaimer:" not in site or "Avertissement" not in site:
    errors.append("localized site disclaimer missing")
external_ref = re.compile(r"""<script[^>]+src=['"]https?://|<link[^>]+href=['"]https?://""", re.I)
if external_ref.search(index) or external_ref.search(site_index):
    errors.append("runtime CDN/external script or stylesheet detected")
if "EJEMPLO – NO REAL" not in pwa + style:
    errors.append("demonstration watermark missing")
if any(token in index + site_index + app for token in ("gtag(", "googletagmanager.com", "matomo.js", "plausible.io")):
    errors.append("analytics script detected despite default-off policy")
if "tile.openstreetmap.org" in index + site_index + app:
    errors.append("public OSM tile server reference detected")
for token in ("maplibre-gl", "5.24.1", "pmtiles", "4.5.0", "BSD-3-Clause", "No runtime CDN"):
    if token not in notices:
        errors.append(f"third-party notice missing: {token}")
if errors:
    print("\n".join(errors), file=sys.stderr)
    raise SystemExit(1)
print("s6_provenance_lint=pass ODbL=declared map_assets=local_only acquisition=not_acquired")
