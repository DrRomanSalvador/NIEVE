# Third-party frontend assets

These assets are installed at image build time from the npm registry and served locally by the NIEVE service. No runtime CDN is used.

| Package | Pinned version | License | Release-age evidence |
|---|---:|---|---|
| maplibre-gl | 5.24.1 | BSD-3-Clause | Published 11 Nov 2026; more than 14 days before 13 Dec 2026. |
| pmtiles | 4.5.0 | BSD-3-Clause | Published 10 Aug 2026; more than 14 days before 13 Dec 2026. |

The Docker image contains the package distribution files and the npm lockfile generated during that image build under frontend/vendor. The application does not request these libraries from a public CDN.

The map base tiles are not included yet. A local PMTiles archive requires an accepted resort bbox and a source/license manifest. Until then the MapLibre canvas remains explicitly in the no-base-map state and no public OpenStreetMap tile server is used.
