const { test, expect } = require("@playwright/test");
const fs = require("node:fs");
const path = require("node:path");

test.beforeEach(({}, testInfo) => {
  test.skip(testInfo.project.name !== "chromium-desktop", "Legacy end-to-end suite retained on the original Chromium desktop target; S9j acceptance suite covers the 3x3 matrix.");
});

test("visor horizons, scrubber, playback, provenance and API error state", async ({ page }, testInfo) => {
  await fs.promises.mkdir("artifacts", { recursive: true });
  const horizons = Object.fromEntries(["24h","48h","72h","7d","14d"].map(key => [key, {
    physical_continuity_probability: 0.9, ros_risk_probability: 0.1,
    swe_mm: { p10: 100, p90: 120 }, snow_depth_cm: { p10: 50, p50: 55, p90: 60 },
    liquid_water_drainage_mm: { p50: 0 }, uncertainty: "fixture", ensemble_members: 500
  }]));
  const predictionPayload = {
    mode: "demo", model_version: "0.6.1", forecast_provider: "synthetic_demo",
    weather_provenance: {
      source: "open_meteo", provenance_status: "valid",
      ingested_at: "2026-12-13T10:00:00Z", snapshot_at: "2026-12-13T10:00:00Z",
      snapshot_id: "fixture-snapshot", capture_id: "fixture-capture"
    },
    weather_snapshot_id: "fixture-snapshot", snow_observation: null,
    initial_state: { kind: "synthetic", anchor_source: null, anchor_date: null },
    piste_geospatial: { geometry_status: "SIN_GEOMETRIA_VERIFICADA" },
    result: { model_version: "0.6.1", initial_snow_depth_cm: { p50: 50 }, horizons }
  };
  await page.route("**/ready**", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ status: "ready" })
  }));
  await page.route("**/api/pistes**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify([{ id: "for-001", resort: "formigal", sector: "Tres Hombres–Sextas",
      name: "Pista de prueba", difficulty: "blue" }])
  }));
  await page.route("**/api/predictions/**", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify(predictionPayload)
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ items: [], total_alert_records: 0,
      piste_predictions: [{ piste_id: "for-001", horizons }] })
  }));
  await page.route("**/api/geospatial/pistes**", route => route.fulfill({
    status: 200, contentType: "application/geo+json",
    body: JSON.stringify({ type: "FeatureCollection", retrieved_at: "2026-12-13T10:00:00Z",
      features: [{ type: "Feature", id: "osm-way-1",
        geometry: { type: "LineString", coordinates: [[-0.36,42.77],[-0.35,42.78]] },
        properties: { name: "OSM fixture piste", source: "OpenStreetMap", catalog_piste_id: null,
          geometry_status: "OSM_COMMUNITY_GEOMETRY_NOT_OPERATOR_VERIFIED" } }] })
  }));
  await page.route("**/api/geospatial/satellite/catalogue**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ sentinel1_grd: { count: 1, items: [{ datetime: "2026-12-12T10:00:00Z" }] },
      sentinel2_l2a: { count: 2, items: [] }, processing_status: "CATALOGUE_METADATA_ONLY_NO_PIXELS_PROCESSED" })
  }));
  await page.goto("/?mode=demo");
  await expect(page.getByRole("heading", { level: 1, name: "NIEVE" })).toBeVisible();
  await expect(page.locator("#today")).toBeVisible();
  await expect(page.locator("#today-events")).toBeVisible();
  await expect(page.getByRole("button", { name: "Actualizar" })).toBeVisible();
  await expect(page.getByLabel("Estación")).toBeVisible();
  await expect(page.locator("#source")).toBeVisible();
  await expect(page.locator("#persistence-banner")).toBeHidden();
  await expect(page.locator("#pistes .piste").first()).toBeVisible({ timeout: 30000 });

  // Switch to the explicit synthetic demo mode for deterministic browser checks.
  await page.locator("#source").selectOption("demo");
  await page.locator("#refresh").click();
  await expect(page.locator("#prediction .horizon")).toHaveCount(5, { timeout: 30000 });
  await expect(page.locator("#prediction")).toContainText("Sin observaciones que fijen el manto de partida");
  await expect(page.locator("#prediction")).toContainText("Δ espesor P50 respecto al inicio");
  await expect(page.locator("#prediction")).not.toContainText("SWE · dispersión P10–P90");
  await expect(page.locator("#prediction")).not.toContainText("Espesor · dispersión P10–P90");

  // Anchored state: source/date are visible and absolute magnitudes are restored.
  predictionPayload.initial_state = {
    kind: "anchored", anchor_source: "aramon_public_daily_snow_report",
    anchor_date: "2026-12-13T10:00:00+00:00"
  };
  predictionPayload.snow_observation = {
    source_id: "aramon_public_daily_snow_report", observed_at: "2026-12-13T10:00:00+00:00",
    depth_min_cm: 40, depth_max_cm: 60, spatial_scope: "sector_report_not_individual_piste"
  };
  await page.locator("#refresh").click();
  await expect(page.locator("#prediction")).toContainText("Anclaje sectorial: aramon_public_daily_snow_report");
  await expect(page.locator("#prediction")).toContainText("11:00");
  await expect(page.locator("#prediction")).toContainText("SWE · dispersión P10–P90");


  const expected = [
    ["24h", "24 horas"], ["48h", "48 horas"], ["72h", "72 horas"],
    ["7d", "7 días"], ["14d", "14 días"]
  ];
  for (const [value, label] of expected) {
    await page.locator("#horizon").selectOption(value);
    await expect(page.locator("#horizon-label")).toHaveText(label);
  }

  await page.locator("#horizon-scrubber").evaluate(el => { el.value = "2"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  await expect(page.locator("#horizon-label")).toHaveText("72 horas");
  await page.locator("#play-timeline").click();
  await expect(page.locator("#play-timeline")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#horizon-label")).not.toHaveText("72 horas", { timeout: 5000 });
  await page.locator("#play-timeline").click();
  await expect(page.locator("#play-timeline")).toHaveAttribute("aria-pressed", "false");

  await expect(page.locator("#evidence-layers")).toContainText("MODELADO");
  await expect(page.locator("#evidence-layers")).toContainText("ROS");
  await expect(page.locator("#evidence-layers")).toContainText("P10–P90");
  await expect(page.locator("#evidence-layers")).toContainText("Continuidad física modelada");
  await expect(page.locator("#evidence-layers")).not.toContainText("SATELITE");
  await expect(page.locator("#evidence-layers")).not.toContainText("MEDIDA_ESTACION_PUBLICA");
  await expect(page.locator("#evidence-layers")).not.toContainText("MEDIDA_ESTACION_CLIENTE");
  await expect(page.locator("#evidence-layers")).not.toContainText("FIXTURE");
  await expect(page.locator("#snapshot-meta")).toContainText("Procedencia:");
  await expect(page.locator("#snapshot-meta")).toContainText("Primer instante del pronóstico (ISO/UTC):");
  await expect(page.locator("#snapshot-meta")).toContainText("VERIFICADO · observación sectorial disponible");
  await expect(page.locator("#summary-catalog")).toContainText("1 pista");
  await expect(page.locator("#piste-map")).toContainText("Tres Hombres–Sextas");
  await expect(page.locator("#piste-map .schematic-node").first()).toBeVisible();
  await expect(page.locator("#geo-map")).toHaveClass(/leaflet-container/, { timeout: 15000 });
  await expect(page.locator("#geo-source-status")).toContainText("OpenStreetMap");
  await expect(page.locator("#satellite-status")).toContainText("Sentinel-1 GRD: 1");
  await expect(page.locator("#dem-source-status")).toContainText("CNIG");
  await expect(page.locator("#geo-map svg path").first()).toBeVisible();
  await expect(page.locator("#map-evidence")).toContainText("OSM");
  await expect(page.locator(".schematic-notice")).toContainText("no son tracks GNSS");

  // Explicit geospatial fixture is visibly synthetic and never persisted.
  await page.locator("#load-geospatial-demo").click();
  await expect(page.locator("#geospatial-demo-status")).toContainText("FIXTURE / DEMO NO VERIFICADO EN CAMPO");
  await expect(page.locator("#geospatial-demo-status")).toContainText("no hay GeoTIFF");
  await expect(page.locator("#geospatial-demo-status")).toContainText("no se ha guardado ni persistido");
  await expect(page.locator(".leaflet-control-layers")).toContainText("OSM comunitario");
  await expect(page.locator(".leaflet-control-layers")).toContainText("Track GNSS · FIXTURE");
  await expect(page.locator(".leaflet-control-layers")).toContainText("Huella Sentinel-2 · FIXTURE");
  await page.locator("#clear-geospatial-demo").click();
  await expect(page.locator("#geospatial-demo-status")).toContainText("Fixture retirada");

  // The station pilot drawer validates a client fixture against the API schema only.
  await page.locator("#pilot-drawer summary").click();
  await page.locator("#pilot-kind").selectOption("snow_json");
  await page.locator("#pilot-file").setInputFiles({
    name: "station-fixture.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify({
      observation_id: "fixture-1", piste_id: "for-001", sample_site_id: "site-1",
      observed_at: "2026-12-13T10:00:00Z", latitude: 42.7, longitude: -0.3,
      snow_depth_cm: 25, measurement_method: "manual-fixture",
      quality_flag: "unchecked", operator_or_source: "CI fixture"
    }))
  });
  await page.locator("#pilot-validate").click();
  await expect(page.locator("#pilot-result")).toContainText("VALID", { timeout: 10000 });
  await expect(page.locator("#pilot-result")).toContainText("1 aceptados");
  await expect(page.locator("#pilot-result")).toContainText("No se ha guardado");

  await page.route("**/api/geospatial/track/analyse", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({
      track: { point_count: 2, horizontal_length_m: 850, cumulative_ascent_gnss_m: 12, cumulative_descent_gnss_m: 0 },
      track_geojson: { type: "Feature", geometry: { type: "LineString", coordinates: [[-0.36,42.77,1800],[-0.35,42.78,1812]] }, properties: {} },
      dem: { status: "AUSENTE_NO_VERIFICADO", sample_count: 0 }, persisted: false
    })
  }));
  await page.locator("#geospatial-processing summary").click();
  await page.locator("#track-file").setInputFiles({
    name: "track.gpx", mimeType: "application/gpx+xml",
    buffer: Buffer.from("<gpx><trk><trkseg><trkpt lat='42.7' lon='-0.3'><ele>1800</ele><time>2026-12-13T10:00:00Z</time></trkpt></trkseg></trk></gpx>")
  });
  await page.locator("#track-analyse").click();
  await expect(page.locator("#track-result")).toContainText("850 m");
  await expect(page.locator("#track-result")).toContainText("No persistido");

  await page.route("**/api/geospatial/sentinel2/analyse", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({
      product_id: "S2-E2E", pixel_count: 100, valid_pixel_fraction: 0.8,
      cloud_shadow_masked_fraction: 0.1, scl_snow_ice_fraction_of_valid_pixels: 0.5,
      ndsi_valid_pixel_median: 0.42,
      footprint_geojson: { type: "Polygon", coordinates: [[[-0.4,42.7],[-0.3,42.7],[-0.3,42.8],[-0.4,42.8],[-0.4,42.7]]] },
      processing_status: "PIXELS_PROCESSED_IN_MEMORY"
    })
  }));
  await page.locator("#sentinel2-processing summary").click();
  for (const id of ["#s2-b03","#s2-b11","#s2-scl"]) {
    await page.locator(id).setInputFiles({ name: id.slice(1)+".tif", mimeType: "image/tiff", buffer: Buffer.from("fixture") });
  }
  await page.locator("#s2-process").click();
  await expect(page.locator("#s2-result")).toContainText("SCL 11 entre válidos");
  await expect(page.locator("#geo-map .leaflet-overlay-pane path")).toHaveCount(3);
  await page.route("**/api/geospatial/sentinel1/analyse", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({
      product_id: "S1-RTC-E2E", orbit_direction: "ascending", incidence_angle_deg: 37.5,
      vv: { median_db: -12 }, vh: { median_db: -19 },
      footprint_geojson: { type: "Polygon", coordinates: [[[-0.4,42.7],[-0.3,42.7],[-0.3,42.8],[-0.4,42.8],[-0.4,42.7]]] },
      snow_state_inference: "NOT_PERFORMED"
    })
  }));
  await page.locator("#sentinel1-processing summary").click();
  await page.locator("#s1-vv").setInputFiles({ name: "VV.tif", mimeType: "image/tiff", buffer: Buffer.from("fixture") });
  await page.locator("#s1-vh").setInputFiles({ name: "VH.tif", mimeType: "image/tiff", buffer: Buffer.from("fixture") });
  await page.locator("#s1-process").click();
  await expect(page.locator("#s1-result")).toContainText("Inferencia de estado de nieve: NO REALIZADA");

  await page.screenshot({ path: "artifacts/" + testInfo.project.name + "-visor-provenance.png", fullPage: true });

  // Force a real HTTP 503 response at the alert endpoint and assert the visible error state.
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: "CI-only simulated persistence outage" })
  }));
  await page.locator("#refresh").click();
  await expect(page.locator("#connection-label")).toContainText("503", { timeout: 15000 });
  await expect(page.locator("#alerts")).toContainText("HTTP 503");
  await expect(page.locator("#persistence-banner")).toBeHidden();
  await expect(page.locator("#alerts")).toContainText("no se han actualizado");
  await page.screenshot({ path: "artifacts/" + testInfo.project.name + "-visor-error-503.png", fullPage: true });
});

test("readiness schema_missing and connection_error stay visible and explain HTTP 503", async ({ page }) => {
  let readinessState = "schema_missing";
  await page.route("**/ready**", route => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: { persistence: {
      status: readinessState,
      detail: readinessState === "schema_missing" ? "required_tables_missing" : "database_probe_failed"
    } } })
  }));
  await page.route("**/api/pistes**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify([{ id: "for-001", name: "Pista de prueba", sector: "Anayet", resort: "formigal", difficulty: "blue" }])
  }));
  await page.route("**/api/predictions/**", route => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ detail: "schema_missing; migración pendiente" })
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ detail: "schema_missing; migración pendiente" })
  }));
  await page.goto("/");
  await expect(page.locator("#persistence-banner")).toBeVisible();
  await expect(page.locator("#persistence-banner")).toContainText("Modo demostración: los resultados no se guardan");
  await expect(page.locator("#persistence-banner")).toContainText("schema_missing");
  await expect(page.locator("#prediction")).toContainText("schema_missing; migración pendiente");
  await expect(page.locator("#alerts")).toContainText("schema_missing; migración pendiente");

  readinessState = "connection_error";
  await page.locator("#refresh").click();
  await expect(page.locator("#persistence-banner")).toContainText("connection_error");
  await expect(page.locator("#prediction")).toContainText("No se pudo verificar la conexión con PostgreSQL");
});
