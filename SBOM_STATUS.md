# SBOM status — PARTIAL / NOT RELEASE-READY\n\nReference source commit: `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5` (production deployment `1d05f65a-fbb7-486c-9036-569031a5c5b9`, SUCCESS). No SBOM was generated or independently verified for this intervention.

Current SBOM.json is a partial direct-declaration inventory only. It is not a complete transitively resolved SBOM and must not be used as a licence clearance certificate.

A complete release SBOM must be generated from the exact isolated build environment and include:
- all direct and transitive Python, Node, OS/container and vendored components;
- exact resolved versions and package URLs;
- SHA-256 hashes for distributed package artifacts where available;
- declared and verified licence identifiers/texts;
- dependency relationships and source locations;
- excluded build-only tools clearly separated from shipped runtime components.

The repository does not currently contain a reproducibly generated, complete SBOM from the exact commercial distribution environment. This remains a release blocker. Do not mark the IP or dependency gate complete.
