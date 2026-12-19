# Product and demo status

- Deployed base: commit 280ce776; current branch is not deployed.
- Formigal and Panticosa are selectable in the existing UI.
- Runtime fail-closed commercial-mode gate from PR #191 has been copied into this branch's backend and frontend; it has not been run in CI. Legacy adapter and references remain in source, so no commercial ZIP is cleared.
- AEMET station and daily history adapters exist in PR #191 but the PR is closed unmerged; their live production execution is not proven.
- ECMWF AIFS persistence is not verified.
- CLMS catalogue discovery exists; product raster and QA pipeline are not proven live.
- CSV/PDF endpoints are documented, but no complete production download/reopen evidence is archived here.
- Historical browser E2E failed 18 assertions; updated commercial-mode UI and tests are on this branch but have not been executed. Moving E2E to manual does not make tests pass.
- Demo fixtures must be labelled synthetic and separated from observed/forecast data.

The demo script must disclose every unavailable source and must not imply live coverage or validated predictions.
