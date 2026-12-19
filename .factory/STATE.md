# CSV Audit — factory state

- Last verified legacy CI: run 50495924593, commit bd74acd7cf7427f37af47a3dd2cd53833c46d18f, conclusion SUCCESS.
- Current factory: .github/workflows/mvp.yml; it runs unit tests, static privacy/injection guard, Playwright file:// tests, ZIP packaging, SHA-256 verification and uploads a 30-day artifact.
- New factory CI: not yet verified at time of this commit.
- Unit suite: 10 Node tests authored.
- E2E suite: valid CSV, structural errors, duplicate records, reset, desktop/mobile viewport capture, download and zero HTTP(S) request assertion.
- Security: DOM rendering uses createElement/textContent; CSP meta added; static guard rejects innerHTML, eval, XMLHttpRequest and fetch.
- Product bundle: offline HTML/CSS/JS, three demo CSVs and documentation.
- Legal gate: CONDITIONAL / FAIL for commercial sale. Seller legal identity, fiscal details and buyer contact remain [COMPLETAR]. Proposed price €29 is explicitly non-binding and no checkout exists.
- Cost: €0.00 charged/committed by this workflow; GitHub Actions usage remains subject to account quota.
- Remaining verification: first successful mvp.yml run, generated ZIP/hash, artifact download, screenshots and browser run evidence.
- Status: NOT SELLABLE until legal gate and all technical checks are verified.
