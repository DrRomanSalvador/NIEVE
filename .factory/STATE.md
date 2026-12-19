# CSV Audit — factory state

- Last verified technical run before the legal-document placeholder revision: run 50497908247, commit 5adebcd1b85bc16bcff267cff3c50fe4e9451116, SUCCESS.
- That run produced ZIP SHA-256 edcfc5b862d729a3c1272f91a44c2904b9f43364eac97befd1e75cadf576032b; it is superseded because seller identifiers have since been replaced with placeholders.
- Current source commit: 41994c3bb94a92607ce3a53c2fb4aae5121d926c.
- Current release CI: pending; it must rebuild the package with placeholders and rerun tests.
- Automated suite: 10 Node unit tests and 5 Playwright E2E tests; the previous run passed all 15.
- E2E runs against the extracted release ZIP via file://, verifies local CSV processing, report download, zero HTTP(S) requests, reset, mobile viewport and the 20 MB limit.
- Screenshots: evidence/desktop-valid.png and evidence/mobile-valid.png.
- Demo files are synthetic fixtures, not three customer or production CSV datasets.
- Security checks: createElement/textContent rendering, CSP meta policy, static guard against innerHTML, eval, XMLHttpRequest and fetch.
- Legal gate: CONDITIONAL / NOT CLEARED FOR SALE. Seller identity, NIF, domicile and contact are [COMPLETAR] pending explicit verification and authorization. Fiscal status, VAT/invoicing, compliant digital-content consent/confirmation flow and independent legal/tax review are unresolved.
- Pricing: no definitive price; €29 remains a non-binding internal proposal.
- Distribution: GitHub Actions artifact only; no hosting, checkout or payment.
- Cost: €0.00 paid services; GitHub Actions quota remains account-dependent.
- Status: TECHNICAL PACKAGE PENDING REBUILD; NOT SELLABLE.
