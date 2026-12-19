# Commercial build gate — NIEVE

**Decision at 19-12-2026:** COMMERCIAL BUILD NOT CLEARED.

1. Open-Meteo Free hosted API is non-commercial only and is excluded from commercial use.
2. Aramón content is link-only until written commercial permission is held.
3. AEMET reuse is commercially permitted under its general notice for documents subject to it, with attribution, metadata preservation and no distortion; verify product-specific restrictions.
4. ECMWF Open Data applicable subset is CC BY 4.0 with required ECMWF attribution and disclaimer.
5. CLMS permits commercial use under its data policy with source attribution and disclosure of modifications.
6. Licence clearance does not mean connector execution, ingestion, persistence, coverage, latency or product QA has been demonstrated.

## Important implementation status

The deployed main SHA's README records Open-Meteo public forecast mode in the live product. PR #191 attempts to hard-disable Open-Meteo in commercial mode but is closed without merge; its checks include failures. Therefore the commercial exclusion is recorded in this branch's source registry and policy documents, but a tested code-level commercial build gate has not been merged into main or production.

Until a passing implementation exists, do not distribute the current production deployment as a commercially cleared build. Do not deploy this branch. No paid plan or provider is activated.
