# Product and demo status

- Deployed base: commit 280ce776; current branch is not deployed.
- Formigal and Panticosa are selectable in the existing UI.
- The current UI/forecast path still contains legacy Open-Meteo references; not a commercially cleared build.
- AEMET station and daily history adapters exist in PR #191 but the PR is closed unmerged; their live production execution is not proven.
- ECMWF AIFS persistence is not verified.
- CLMS catalogue discovery exists; product raster and QA pipeline are not proven live.
- CSV/PDF endpoints are documented, but no complete production download/reopen evidence is archived here.
- Browser E2E currently fails in the historical run; moving it to manual/nightly does not make the underlying tests pass.
- Demo fixtures must be labelled synthetic and separated from observed/forecast data.

The demo script must disclose every unavailable source and must not imply live coverage or validated predictions.
