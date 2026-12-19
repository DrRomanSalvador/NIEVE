# CSV Audit — factory state

- Last verified release commit: 0fef45297e4d719f2247e98adcd4f8a355b6a285.
- CI: run 50498356149 — SUCCESS. https://github.com/DrRomanSalvador/NIEVE/actions/runs/50498356149
- Artifact: csv-audit-v1.0.0, GitHub artifact ID 17313589151, 327621 bytes, retained until 2027-01-18.
- Product ZIP: dist/csv-audit-v1.0.0.zip, 15536 bytes.
- Product ZIP SHA-256: edea10cf80e2874d7d3e310cc5b104812b26e2a6ccb9f85a8d20e9a9919b1222.
- Verification: artifact archive and product ZIP integrity checked; SHA-256 matches; product ZIP extracted and browser-tested via file://.
- Unit tests: 10/10 PASS.
- Playwright: 6/6 PASS, including valid CSV, structural errors, duplicate records, reset, report download, >20 MB rejection, invalid UTF-8 rejection, empty-cell row/column reporting, mobile viewport and zero HTTP(S) requests after local file selection.
- Screenshots: evidence/desktop-valid.png and evidence/mobile-valid.png in the CI artifact.
- Demo files: valid.csv, errors.csv, duplicates.csv. They are synthetic fixtures, not three customer/production CSVs.
- Privacy/security: CSV stays in the browser in the tested flow; no HTTP(S) requests observed after file selection. CSP meta present; DOM uses createElement/textContent; static CI guard rejects innerHTML, eval, XMLHttpRequest and fetch.
- Legal gate: CONDITIONAL / NOT CLEARED FOR SALE. Seller identity, NIF, domicile and contact remain [COMPLETAR]. Tax status, VAT/invoicing, compliant digital-content consent/confirmation flow and independent legal/tax review are unresolved.
- Price: no definitive price. €29 is a non-binding proposal only.
- Distribution: downloadable GitHub Actions artifact; no hosting, checkout or payment.
- Cost: €0.00 paid services; GitHub Actions usage remains subject to account quota.
- Status: TECHNICAL MVP PACKAGED AND VERIFIED; NOT SELLABLE UNTIL LEGAL GATE IS CLOSED.
