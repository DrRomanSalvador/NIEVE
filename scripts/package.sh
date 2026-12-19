#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist/csv-audit-v1.0.0 dist/csv-audit-v1.0.0.zip
mkdir -p dist/csv-audit-v1.0.0/demo evidence .factory
cp csv-audit/{index.html,style.css,app.js} dist/csv-audit-v1.0.0/
cp demo/*.csv dist/csv-audit-v1.0.0/demo/
cp README-CSV-AUDIT.md dist/csv-audit-v1.0.0/README.md
cp CHANGELOG-CSV-AUDIT.md dist/csv-audit-v1.0.0/CHANGELOG.md
cp docs/{LICENSE,PRIVACY.md,REFUND.md,PRICING.md,SALES.md,TERMS.md,LEGAL_STATUS.md} dist/csv-audit-v1.0.0/
for f in LICENSE PRIVACY.md REFUND.md PRICING.md SALES.md TERMS.md LEGAL_STATUS.md; do
  test -s "dist/csv-audit-v1.0.0/$f"
done
grep -q "NO AUTORIZADO PARA COMERCIALIZACIÓN" dist/csv-audit-v1.0.0/LEGAL_STATUS.md
grep -q "Dr.SalvadorRoman@gmail.com" dist/csv-audit-v1.0.0/TERMS.md
grep -q "72100948L" dist/csv-audit-v1.0.0/TERMS.md
grep -q "72100948L" dist/csv-audit-v1.0.0/SALES.md
grep -q "72100948L" dist/csv-audit-v1.0.0/LEGAL_STATUS.md
(cd dist && zip -qr csv-audit-v1.0.0.zip csv-audit-v1.0.0)
test -s dist/csv-audit-v1.0.0.zip
sha256sum dist/csv-audit-v1.0.0.zip > SHA256.txt
sha256sum -c SHA256.txt
unzip -t dist/csv-audit-v1.0.0.zip
cat > .factory/EVIDENCE.md <<EOF
# CI evidence
- Commit: ${GITHUB_SHA:-local}
- Run: ${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-DrRomanSalvador/NIEVE}/actions/runs/${GITHUB_RUN_ID:-unknown}
- Unit and Playwright tests must pass before packaging.
- E2E screenshots: evidence/desktop-valid.png and evidence/mobile-valid.png.
- Network: E2E asserts zero HTTP(S) requests after local file selection.
- Test fixtures: valid.csv, errors.csv, duplicates.csv.
- Legal documents are included in ZIP and static packaging assertions pass.
- Commercial gate: NOT AUTHORIZED. Tax position, VAT, compliant checkout/consent flow and independent legal/tax review remain unverified.
- Seller name, NIF, address and email are published in customer documents with owner authorization.
- Cost: €0.00 workflow spend; GitHub plan quotas remain account-dependent.
EOF
