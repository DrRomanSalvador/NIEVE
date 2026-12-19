# CSV Audit — release state

- Product: browser-only CSV structural quality auditor.
- User flow: select/drop a CSV (maximum 20 MB) → parse locally → inspect structural checks → download text report.
- Privacy: file contents remain in the browser; no backend, telemetry, external API, or third-party dataset.
- Checks: empty/duplicate headers, inconsistent row widths, blank rows, empty cells, duplicate records, delimiter and dimensions.
- Known limits: no semantic validation against a business schema; no spreadsheet formula evaluation; no persistence; no upload; CSV parser handles standard quoted fields but is not a full RFC 4180 conformance suite.
- Deployment URL: pending GitHub Pages enablement and successful workflow.
- Tests: Node built-in assertions in csv-audit/test.js; result pending Actions run.
- Cost: €0.00; no paid services or checkout.
