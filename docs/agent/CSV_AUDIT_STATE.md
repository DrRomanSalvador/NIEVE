# CSV Audit — release state

- Product: browser-only CSV structural quality auditor.
- User flow: select/drop a CSV (maximum 20 MB) → parse locally → inspect structural checks → download text report.
- Privacy: file contents remain in the browser; no backend, telemetry, external API, or third-party dataset.
- Checks: empty/duplicate headers, inconsistent row widths, blank rows, empty cells, duplicate records, delimiter and dimensions.
- Known limits: no semantic validation against a business schema; no spreadsheet formula evaluation; no persistence; no upload; parser supports standard quoted fields but is not a full RFC 4180 conformance suite.
- Deployment: blocked. GitHub Pages terms prohibit free hosting for online businesses and commercial SaaS; no authorized Cloudflare Pages/Workers, Vercel, or Netlify deployment credential is connected.
- Tests: Node built-in assertions in csv-audit/test.js; GitHub Actions run 50495568374 pending final result at last check.
- Cost: €0.00; no paid services or checkout.
