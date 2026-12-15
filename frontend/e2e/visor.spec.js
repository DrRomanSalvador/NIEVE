const { test, expect } = require("@playwright/test");
const fs = require("node:fs");
const path = require("node:path");

test.beforeEach(({}, testInfo) => {
  test.skip(testInfo.project.name !== "chromium-desktop", "Legacy end-to-end suite retained on the original Chromium desktop target; S9j acceptance suite covers the 3x3 matrix.");
});

test("MVP horizons, provenance, Formigal schematic and API error state", async ({ page }, testInfo) => {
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
  await page.route("**/api/v1/geospatial/erhin/layers", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({
      status: "AVAILABLE", services: [
        { service_id: "snow_stakes", status: "AVAILABLE", title: "ERHIN snow stakes", url: "https://gis.miteco.gob.es/geoserver/agua/Pertigas_Erhin/wms", layers: [{ name: "agua:Pertigas_Erhin", title: "Pértigas ERHIN", crs: ["EPSG:25830"] }] },
        { service_id: "telenivometers", status: "AVAILABLE", title: "ERHIN telenivometers", url: "https://gis.miteco.gob.es/geoserver/agua/Telenivometros_Erhin/wms", layers: [{ name: "agua:Telenivometros_Erhin", title: "Telenivómetros ERHIN", crs: ["EPSG:25830"] }] },
        { service_id: "snow_subbasins", status: "AVAILABLE", title: "ERHIN snow sub-basins", url: "https://gis.miteco.gob.es/geoserver/agua/Subcuencas_Nivales/wms", layers: [{ name: "agua:Subcuencas_Nivales", title: "Subcuencas nivales", crs: ["EPSG:25830"] }] },
        { service_id: "glaciers", status: "AVAILABLE", title: "ERHIN Pyrenees glaciers", url: "https://wms.mapama.gob.es/sig/Agua/ERHIN/Glaciares/wms.aspx", layers: [{ name: "agua:Glaciares_Erhin", title: "Glaciares del Pirineo", crs: ["EPSG:25830"] }] }
      ]
    })
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ items: [], total_alert_records: 0,
      piste_predictions: [{ piste_id: "for-001", horizons }] })
  }));
  await page.goto("/?mode=demo");
  await expect(page.getByRole("heading", { level: 1, name: "NIEVE" })).toBeVisible();
  await expect(page.locator("#today")).toBeVisible();
  await expect(page.locator("#today-events")).toBeVisible();
  await expect(page.getByRole("button", { name: "Actualizar", exact: true })).toBeVisible();
  await expect(page.getByLabel("Estación")).toBeVisible();
  await expect(page.locator("#source")).toBeVisible();
  await expect(page.locator("#persistence-banner")).toBeHidden();
  await expect(page.locator("#pistes .piste").first()).toBeVisible({ timeout: 30000 });
  await expect(page.locator("#geo-source-status")).toContainText("MITECO ERHIN WMS: 4 capas disponibles", { timeout: 30000 });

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
  await expect(page.locator("#geo-map")).toContainText("Cartografía comunitaria externa");
  await expect(page.locator("#geo-map iframe")).toHaveAttribute("title", /OpenSnowMap/);
  await expect(page.locator("#geo-map")).not.toHaveClass(/leaflet-container/);
  await expect(page.locator("#geo-source-status")).toContainText("OpenSnowMap");
  await expect(page.locator("#map-evidence")).toContainText("GPS AUSENTE / NO VERIFICADO");
  await expect(page.locator(".schematic-notice")).toContainText("No representa trazados, distancias, pendientes ni posiciones reales");

  // Phase 5 station-upload controls are deliberately excluded from this MVP.
  await expect(page.locator("#pilot-drawer")).toHaveCount(0);
  await expect(page.locator("#pilot-file")).toHaveCount(0);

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
