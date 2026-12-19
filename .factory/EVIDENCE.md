# CSV Audit — evidence status

## Previous verified build
- Workflow run: 50497312606 (SUCCESS)
- Commit: 7f4bebf9ff7cef7216a5f1c891ae163cb5b71c9d
- Unit tests: 10/10 PASS
- Playwright E2E: 5/5 PASS
- This run's ZIP did not yet include the seller NIF.

## Current legal-document update
- Seller name, NIF, postal address and contact email are included in customer documents with the owner's express authorization.
- Packaging asserts that all legal documents are present, that the legal status remains NOT AUTHORIZED FOR COMMERCIALIZATION, that the contact email is included, and that the NIF is present in TERMS.md, SALES.md and LEGAL_STATUS.md.
- This commit must be validated by GitHub Actions before any new ZIP hash or artifact is certified.
- Commercial gate remains NOT AUTHORIZED: tax registration/status, VAT and invoicing, compliant order/confirmation flow, express consent for immediate digital supply and independent legal/tax review remain unresolved.
