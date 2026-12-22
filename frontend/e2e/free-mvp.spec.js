const { test, expect } = require("@playwright/test");
const fs = require("node:fs");
const path = require("node:path");

const generated = "2026-12-22T00:00:00Z";
const start = new Date("2026-12-22T00:00:00Z");
const rows = Array.from({ length: 56 }, (_, i) => ({
  valid_at: new Date(start.getTime() + (i < 24 ? i : 24 + (i - 24) * 6) * 3600000).toISOString(),
  temperature_c: -3 + i * 0.1,
  relative_humidity_pct: 82,
  wet_bulb_c: -4,
  wind_speed_kmh: 18,
  wind_gust_kmh: 28,
  precipitation_mm: 0.2,
  precipitation_period_hours: i < 24 ? 1 : 6
}));
const forecasts = Object.fromEntries(["Formigal", "Panticosa"].map((area, i) => [area, {
  source: "MET Norway Locationforecast 2.0",
  model_basis: "Global high-resolution forecast model (fixture)",
  model_updated_at: generated,
  retrieved_at: generated,
  freshness: "LIVE",
  horizon_days: 9,
  requested_point: { latitude: i === 0 ? 42.7771 : 42.7044, longitude: i === 0 ? -0.3593 : -0.2753, altitude_m: 1800, altitude_source: i === 0 ? "operator_supplied_forecast_point" : "MET Norway model grid elevation", coordinate_source: i === 0 ? "user_supplied" : "existing_repo_configuration_not_independently_verified" },
  model_grid_point: { latitude: i === 0 ? 42.7771 : 42.7044, longitude: i === 0 ? -0.3593 : -0.2753, altitude_m: 1800 },
  rows,
  daily: Array.from({ length: 9 }, (_, day) => ({
    date: new Date(Date.parse("2026-12-22T00:00:00Z") + day * 86400000).toISOString().slice(0, 10),
    temperature_min_c: -4, temperature_max_c: 1,
    precipitation_mm_sum_of_forecast_intervals: day === 0 ? 4.8 : 0.8,
    precipitation_coverage_status: "COMPLETE", precipitation_coverage_hours: 24,
    forecast_steps: day === 0 ? 24 : 4
  }))
}]));
const fixtures = {
  conditions: { schema_version: "1.0", generated_at: generated, status: "AVAILABLE",
    source: "MET Norway", areas: { Formigal: rows[0], Panticosa: rows[0] } },
  forecast: { schema_version: "1.0", generated_at: generated, status: "AVAILABLE",
    source: "MET Norway Locationforecast 2.0", model_basis: "Global high-resolution forecast model (fixture)",
    horizon_days: 9, areas: forecasts, daily: { Formigal: forecasts.Formigal.daily, Panticosa: forecasts.Panticosa.daily } },
  map: { schema_version: "1.0", generated_at: generated, retrieved_at: generated, elevation_retrieved_at: generated, freshness_minutes: 1440, status: "AVAILABLE", source: "OpenStreetMap",
    centres: [{ name: "Formigal", latitude: 42.7771, longitude: -0.3593, coordinate_source: "user_supplied" },
      { name: "Panticosa", latitude: 42.7044, longitude: -0.2753, coordinate_source: "existing_repo_configuration_not_independently_verified" }],
    features: [{ type: "Feature", id: "fixture-1", geometry: { type: "LineString",
      coordinates: [[-0.40, 42.75], [-0.39, 42.76]] }, properties: { name: "Pista fixture" } }],
    feature_count: 1 },
  history: { schema_version: "1.0", generated_at: generated, status: "PARTIAL",
    source: "NIEVE snapshots", items: [{ snapshot: "fixture.json", generated_at: generated, forecast_rows: 112, status: "PERSISTED" }],
    reason: "Fixture history only." },
  alerts: { schema_version: "1.0", generated_at: generated, status: "STALE",
    reason: "Formigal:forecast_stale", alerts: [], maximum_window_hours: 24,
    thresholds: { precipitation_24h_mm: 20, wind_gust_24h_kmh: 60, status: "UNVALIDATED_DEFAULTS_NOT_OPERATOR_APPROVED" } },
  comparison: { schema_version: "1.0", generated_at: generated, status: "AVAILABLE",
    areas: { Formigal: { temperature_c: -3 }, Panticosa: { temperature_c: -2 } } },
  planner: { schema_version: "1.0", generated_at: generated, status: "PARTIAL",
    areas: { Formigal: { status: "FAVOURABLE_SCREENING_WINDOW", favourable_forecast_hours_screening: 8,
      evaluated_hourly_intervals: 20, threshold_wet_bulb_c: -2, threshold_status: "UNVALIDATED_DEFAULT", observed: false },
      Panticosa: { status: "NO_FAVOURABLE_WINDOW", favourable_forecast_hours_screening: 0,
        evaluated_hourly_intervals: 20, threshold_wet_bulb_c: -2, threshold_status: "UNVALIDATED_DEFAULT", observed: false } },
    thresholds: { wet_bulb_c: -2, status: "UNVALIDATED_DEFAULT_NOT_OPERATOR_APPROVED" } },
  reliability: { schema_version: "1.0", generated_at: generated, status: "PARTIAL",
    forecast: {
      status: "available", rows: 112,
      area_row_counts: { Formigal: 56, Panticosa: 56 },
      area_horizons_days: { Formigal: 9, Panticosa: 9 },
      required_variable_counts: { temperature_c: 24, relative_humidity_pct: 24, wind_speed_kmh: 24, wet_bulb_c: 24, precipitation_mm: 12 },
      area_variable_counts: {
        Formigal: { temperature_c: 24, relative_humidity_pct: 24, wind_speed_kmh: 24, wet_bulb_c: 24, precipitation_mm: 24 },
        Panticosa: { temperature_c: 24, relative_humidity_pct: 24, wind_speed_kmh: 24, wet_bulb_c: 24, precipitation_mm: 24 }
      }
    },
    sources: [
      { id: "met_norway_formigal", name: "MET Norway · Formigal", status: "available", last_ok: generated },
      { id: "met_norway_panticosa", name: "MET Norway · Panticosa", status: "available", last_ok: generated }
    ],
    blocked_sources: [{ id: "aemet", name: "AEMET", status: "blocked", reason: "No adapter configured." }] }
};

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => { Date.now = () => Date.parse("2026-12-22T00:00:00Z"); });
});

test("free MVP renders its eight contracts, resort forecast, map and stale-alert abstention", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    const payload = fixtures[name];
    if (!payload) return route.fulfill({ status: 404, body: "fixture missing" });
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(payload) });
  });

  await page.goto("/");
  await expect(page.locator("#kpi-contracts")).toHaveText("8/8");
  await expect(page.locator("#kpi-rows")).toHaveText("112");
  await page.locator('[data-tab="forecast"]').click();
  await expect(page.locator("#forecast-data")).toContainText("MET Norway Locationforecast 2.0");
  await expect(page.locator("#forecast-data")).toContainText("Modelo subyacente");
  await expect(page.locator("#forecast-data")).toContainText("altitud de referencia");
  await expect(page.locator("#forecast-data")).toContainText("aportada por el operador");
  await expect(page.locator("#forecast-data")).toContainText("coordenadas aportadas por el operador");
  await expect(page.locator("#forecast-data")).toContainText("Formigal");
  await expect(page.locator("#forecast-data")).toContainText("Panticosa");

  await page.locator('[data-tab="map-panel"]').click();
  await expect(page.locator("#map svg")).toBeVisible();
  await expect(page.locator("#map-result")).toContainText("geometrías OSM: 1");

  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data")).toContainText("Contrato de evaluación de alertas desactualizado");
  await expect(page.locator("#alerts-data")).not.toContainText("WIND_GUST");
  await expect(page.locator("#alerts-data")).not.toContainText("Registrar decisión");
  await expect(page.locator("#alerts-data")).toContainText("No se interpreta como ausencia de riesgo");
});

test("free MVP stays within mobile viewport and navigation remains usable", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(fixtures[name]) });
  });

  await page.goto("/");
  await page.locator('[data-tab="planner"]').click();
  await expect(page.locator("#planner-data")).toContainText("Formigal");
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth
  }));
  expect(dimensions.content).toBeLessThanOrEqual(dimensions.viewport + 1);
});


test("decision log appends locally, escapes notes, exports and merges imports without overwriting", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(fixtures[name]) });
  });

  await page.goto("/");
  await page.locator('[data-tab="history"]').click();
  await page.locator("#decision-kind").selectOption("decision");
  await page.locator("#decision-resort").selectOption("Formigal");
  await page.locator("#decision-alert").fill("WIND_GUST_24H");
  await page.locator("#decision-action").selectOption("monitor");
  await page.locator("#decision-note").fill("Revisar <script>no ejecutar</script> con observación de campo.");
  await page.locator("#decision-save").click();

  await expect(page.locator("#decision-data")).toContainText("Decisión · Formigal");
  await expect(page.locator("#decision-data")).toContainText("<script>no ejecutar</script>");
  await expect(page.locator("#decision-data script")).toHaveCount(0);

  const firstEntry = await page.evaluate(() => JSON.parse(localStorage.getItem("nieve.decision-log.v1"))[0]);
  expect(firstEntry.verification).toBe("NOT_INDEPENDENTLY_VERIFIED");
  expect(firstEntry.snapshot_generated_at).toBe(generated);

  const downloadPromise = page.waitForEvent("download");
  await page.locator("#decision-export").click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/^nieve-decision-log-.*\.json$/);
  const stream = await download.createReadStream();
  const chunks = [];
  for await (const chunk of stream) chunks.push(chunk);
  const exported = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  expect(exported.schema).toBe("nieve.decision-log.export.v1");
  expect(exported.entries).toHaveLength(1);
  expect(exported.entries[0].verification).toBe("NOT_INDEPENDENTLY_VERIFIED");

  await page.reload();
  await page.locator('[data-tab="history"]').click();
  await expect(page.locator("#decision-data")).toContainText("Revisar <script>no ejecutar</script>");

  const imported = {
    schema: "nieve.decision.v1",
    id: "imported-outcome-1",
    created_at: "2026-12-22T02:00:00.000Z",
    kind: "outcome",
    resort: "Panticosa",
    action: "confirmed",
    note: "Condición observada por el operador.",
    alert_ref: "Panticosa-WIND-24H",
    snapshot_generated_at: null,
    forecast_model_updated_at: null,
    forecast_retrieved_at: null,
    forecast_freshness: "UNKNOWN",
    forecast_source: "Unknown",
    alerts_snapshot_generated_at: null,
    alert_evaluation_status: "EVALUATED",
    source: "manual_browser_entry",
    verification: "NOT_INDEPENDENTLY_VERIFIED"
  };
  const existing = await page.evaluate(() => JSON.parse(localStorage.getItem("nieve.decision-log.v1"))[0]);
  const payload = {
    schema: "nieve.decision-log.export.v1",
    exported_at: generated,
    storage: "browser_local_only",
    entries: [existing, imported]
  };
  await page.locator("#decision-import").setInputFiles({
    name: "nieve-import.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(payload))
  });
  await expect(page.locator("#decision-status")).toContainText("1 entradas nuevas");
  await expect(page.locator("#decision-status")).toContainText("1 duplicadas omitidas");
  await expect(page.locator("#decision-data")).toContainText("Resultado observado · Panticosa");
  await expect(page.locator("#decision-data")).toContainText("Condición observada por el operador");
});


test("browser-local journal persists a decision and its manually observed outcome", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(fixtures[name]) });
  });

  await page.goto("/");
  await page.locator('[data-tab="history"]').click();
  await page.locator("#decision-kind").selectOption("decision");
  await page.locator("#decision-resort").selectOption("Formigal");
  await page.locator("#decision-alert").fill("Formigal-PRECIP-24H");
  await page.locator("#decision-action").selectOption("act");
  await page.locator("#decision-note").fill("Se decide inspeccionar el acceso antes de actuar.");
  await page.locator("#decision-save").click();
  await expect(page.locator("#decision-data")).toContainText("Decisión · Formigal");
  await expect(page.locator("#decision-data")).toContainText("Formigal-PRECIP-24H");

  await page.reload();
  await page.locator('[data-tab="history"]').click();
  await expect(page.locator("#decision-data")).toContainText("Se decide inspeccionar el acceso");

  await page.locator("#decision-kind").selectOption("outcome");
  await page.locator("#decision-alert").fill("Formigal-PRECIP-24H");
  await page.locator("#decision-action").selectOption("confirmed");
  await page.locator("#decision-note").fill("La condición se observó en la revisión manual posterior.");
  await page.locator("#decision-save").click();
  await expect(page.locator("#decision-data")).toContainText("Resultado observado · Formigal");
  await expect(page.locator("#decision-evaluation")).toContainText("Confirmada");
  await expect(page.locator("#decision-evaluation")).toContainText("Pendiente");

  const entries = await page.evaluate(() => JSON.parse(localStorage.getItem("nieve.decision-log.v1")));
  expect(entries).toHaveLength(2);
  expect(entries[0].alert_ref).toBe("Formigal-PRECIP-24H");
  expect(entries[1].alert_ref).toBe("Formigal-PRECIP-24H");
  expect(entries[0].verification).toBe("NOT_INDEPENDENTLY_VERIFIED");
  expect(entries[0].snapshot_generated_at).toBe(generated);
});


test("published forecast expires in the browser and stale-area alerts and planner windows are suppressed", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  const data = structuredClone(fixtures);
  data.alerts = {
    ...data.alerts,
    status: "EVALUATED",
    alerts: [
      { id: "Formigal-WIND-24H", area: "Formigal", type: "WIND_GUST", value_kmh: 72, horizon: "24h", source: "MET Norway" },
      { id: "Panticosa-PRECIP-24H", area: "Panticosa", type: "PRECIPITATION", value_mm: 25, horizon: "24h", source: "MET Norway" }
    ]
  };
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data[name]) });
  });
  await page.goto("/");
  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data [data-log-alert]")).toHaveCount(2);
  await page.locator("#alerts-data [data-log-alert]").first().click();
  await expect(page.locator("#decision-alert")).toHaveValue("Formigal-WIND-24H");
  await expect(page.locator("#decision-resort")).toHaveValue("Formigal");
  await page.locator('[data-tab="cockpit"]').click();
  await page.evaluate(() => {
    const originalNow = Date.now;
    Date.now = () => originalNow() + 9 * 60 * 60 * 1000;
  });
  await page.locator("#refresh-data").click();
  await expect(page.locator("#cockpit-status")).toContainText("Desactualizada");
  await page.locator('[data-tab="forecast"]').click();
  await expect(page.locator("#forecast-data")).toContainText("Desactualizada");
  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data")).toContainText("Previsión desactualizada");
  await expect(page.locator("#alerts-data")).not.toContainText("WIND_GUST");
  await expect(page.locator("#alerts-data")).not.toContainText("PRECIPITATION");
  await page.locator('[data-tab="trust"]').click();
  await expect(page.locator("#trust-data")).toContainText("stale");
  await page.locator('[data-tab="planner"]').click();
  await expect(page.locator("#planner-data")).toContainText("Cálculo suspendido");
  await expect(page.locator("#planner-data")).not.toContainText("Horas favorables estimadas");
  await page.locator('[data-tab="report"]').click();
  await page.evaluate(() => { window.print = () => {}; });
  await page.locator("#print-report").click();
  await expect(page.locator("#print-document")).toContainText("Previsión stale: valores diarios suprimidos en este informe.");
  await page.locator('[data-tab="trust"]').click();
  await expect(page.locator("#trust-data")).toContainText("stale");
  await expect(page.locator("#trust-data")).toContainText("El timestamp del modelo supera el límite de ocho horas.");
});


test("corrupted local decision log fails closed without overwriting existing browser data", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  await page.addInitScript(() => localStorage.setItem("nieve.decision-log.v1", JSON.stringify([{ schema: "invalid" }])));
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(fixtures[name]) });
  });
  await page.goto("/");
  await page.locator('[data-tab="history"]').click();
  await expect(page.locator("#decision-data")).toContainText("dañado");
  await page.locator("#decision-note").fill("No debe sobrescribir el registro corrupto.");
  await page.locator("#decision-save").click();
  await expect(page.locator("#decision-status")).toContainText("no se modificará");
  const raw = await page.evaluate(() => localStorage.getItem("nieve.decision-log.v1"));
  expect(JSON.parse(raw)).toEqual([{ schema: "invalid" }]);
});


test("screening alert opens a prefilled operator decision entry", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  const data = structuredClone(fixtures);
  data.alerts = {
    ...data.alerts,
    status: "EVALUATED",
    alerts: [{
      id: "Formigal-WIND-24H",
      area: "Formigal",
      type: "WIND_GUST",
      severity: "SCREENING",
      value_kmh: 72,
      horizon: "24h",
      window_start_utc: generated,
      window_end_utc: "2026-12-23T00:00:00Z",
      threshold_kmh: 60,
      source: "MET Norway"
    }]
  };
  await page.addInitScript(() => { Date.now = () => Date.parse("2026-12-22T00:00:00Z"); });
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data[name]) });
  });
  await page.goto("/");
  await page.locator('[data-tab="alerts"]').click();
  await page.locator("[data-log-alert]").click();
  await expect(page.locator('[data-tab="history"]')).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#decision-alert")).toHaveValue("Formigal-WIND-24H");
  await expect(page.locator("#decision-resort")).toHaveValue("Formigal");
  await expect(page.locator("#decision-kind")).toHaveValue("decision");
});


test("fresh timestamps do not mask incomplete required-variable coverage", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  const coverageFixtures = JSON.parse(JSON.stringify(fixtures));
  coverageFixtures.forecast.status = "ERROR";
  coverageFixtures.forecast.reason = "Required forecast variable coverage is incomplete.";
  coverageFixtures.reliability.forecast.status = "error";
  coverageFixtures.reliability.forecast.reason = "Required forecast variable coverage is incomplete.";
  coverageFixtures.reliability.forecast.area_variable_counts.Formigal.temperature_c = 0;
  coverageFixtures.alerts.status = "EVALUATED";
  coverageFixtures.alerts.alerts = [
    { id: "Formigal-WIND-24H", area: "Formigal", type: "WIND_GUST", value_kmh: 72, horizon: "24h", source: "MET Norway" },
    { id: "Panticosa-PRECIP-24H", area: "Panticosa", type: "PRECIPITATION", value_mm: 25, horizon: "24h", source: "MET Norway" }
  ];
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(coverageFixtures[name]) });
  });

  await page.goto("/");
  await expect(page.locator("#cockpit-status")).toContainText("Parcial");
  await page.locator('[data-tab="trust"]').click();
  await expect(page.locator("#trust-data")).toContainText("PARTIAL");
  await expect(page.locator("#trust-data")).toContainText("Required forecast variable coverage is incomplete.");
  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data")).toContainText("Panticosa");
  await expect(page.locator("#alerts-data")).not.toContainText("Formigal-WIND-24H");
});


test("missing Panticosa data remains missing and never inherits Formigal values", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  const data = structuredClone(fixtures);
  delete data.forecast.areas.Panticosa;
  delete data.forecast.daily.Panticosa;
  delete data.conditions.areas.Panticosa;
  delete data.planner.areas.Panticosa;
  delete data.comparison.areas.Panticosa;
  await page.addInitScript(() => { Date.now = () => Date.parse("2026-12-22T00:00:00Z"); });
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data[name]) });
  });
  await page.goto("/");
  await expect(page.locator("#cockpit-status")).toContainText("Parcial");
  await page.locator('[data-tab="forecast"]').click();
  await expect(page.locator("#forecast-data")).toContainText("No existe contrato de previsión para esta estación");
  await page.locator('[data-tab="actual"]').click();
  await expect(page.locator("#actual-data")).toContainText("Panticosa");
  await expect(page.locator("#actual-data")).toContainText("sin dato");
  await page.locator('[data-tab="planner"]').click();
  await expect(page.locator("#planner-data")).toContainText("Panticosa");
  await expect(page.locator("#planner-data")).toContainText("unknown");
  await page.locator('[data-tab="compare"]').click();
  await expect(page.locator("#compare-data")).toContainText("Panticosa");
  await expect(page.locator("#compare-data")).toContainText("UNKNOWN");
  await expect(page.locator("#compare-data")).toContainText("sin dato");
});


test("one stale resort is isolated while the other resort keeps valid screening", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  const data = structuredClone(fixtures);
  const now = Date.parse(generated) + 13 * 60 * 60 * 1000;
  data.forecast.areas.Panticosa.model_updated_at = new Date(now).toISOString();
  data.alerts = {
    ...data.alerts,
    status: "EVALUATED",
    alerts: [
      { id: "Formigal-WIND-24H", area: "Formigal", type: "WIND_GUST", value_kmh: 72, horizon: "24h", source: "MET Norway" },
      { id: "Panticosa-PRECIP-24H", area: "Panticosa", type: "PRECIPITATION", value_mm: 25, horizon: "24h", source: "MET Norway" }
    ]
  };
  await page.addInitScript(value => { Date.now = () => value; }, now);
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data[name]) });
  });
  await page.goto("/");
  await expect(page.locator("#cockpit-status")).toContainText("Parcial");
  await page.locator('[data-tab="actual"]').click();
  await expect(page.locator("#actual-data article").first()).toContainText("sin dato");
  await page.locator('[data-tab="forecast"]').click();
  await expect(page.locator("#forecast-data")).toContainText("Previsión no vigente");
  await expect(page.locator("#forecast-data")).toContainText("Panticosa");
  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data")).toContainText("Panticosa");
  await expect(page.locator("#alerts-data")).not.toContainText("Formigal-WIND-24H");
  await page.locator("#alerts-data [data-log-alert]").click();
  await expect(page.locator("#decision-alert")).toHaveValue("Panticosa-PRECIP-24H");
  await page.locator("#decision-note").fill("Revisar la señal vigente de Panticosa.");
  await page.locator("#decision-save").click();
  const decision = await page.evaluate(() => JSON.parse(localStorage.getItem("nieve.decision-log.v1"))[0]);
  expect(decision.resort).toBe("Panticosa");
  expect(decision.forecast_freshness).toBe("LIVE");
  expect(decision.alert_evaluation_status).toBe("PARTIAL");
  await page.locator('[data-tab="planner"]').click();
  await expect(page.locator("#planner-data")).toContainText("Formigal");
  await expect(page.locator("#planner-data")).toContainText("Panticosa");
  await expect(page.locator("#planner-data")).toContainText("Cálculo suspendido");
  await expect(page.locator("#planner-data")).toContainText("Horas favorables estimadas");
});


test("blocked source suppresses otherwise fresh resort forecast and alerts", async ({ page }) => {
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  const data = structuredClone(fixtures);
  data.reliability.source_status = [
    { id: "met_norway_formigal", name: "MET Norway · Formigal", status: "blocked", last_ok: generated, freshness_minutes: 480, reason: "Source licence not verified." },
    { id: "met_norway_panticosa", name: "MET Norway · Panticosa", status: "available", last_ok: generated, freshness_minutes: 480 }
  ];
  data.alerts = {
    ...data.alerts,
    status: "EVALUATED",
    alerts: [
      { id: "Formigal-WIND-24H", area: "Formigal", type: "WIND_GUST", value_kmh: 72, horizon: "24h", source: "MET Norway" },
      { id: "Panticosa-PRECIP-24H", area: "Panticosa", type: "PRECIPITATION", value_mm: 25, horizon: "24h", source: "MET Norway" }
    ]
  };
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data[name]) });
  });
  await page.goto("/");
  await expect(page.locator("#cockpit-status")).toContainText("Parcial");
  await page.locator('[data-tab="forecast"]').click();
  await expect(page.locator("#forecast-data")).toContainText("Error de fuente");
  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data")).toContainText("Panticosa");
  await expect(page.locator("#alerts-data")).not.toContainText("Formigal-WIND-24H");
  await page.locator('[data-tab="trust"]').click();
  await expect(page.locator("#trust-data")).toContainText("Source licence not verified.");
});


test("fresh last-good forecast remains evaluable after a retrieval error while the error stays visible", async ({ page }) => {
  const data = structuredClone(fixtures);
  data.reliability.sources = data.reliability.sources.map(source =>
    source.id === "met_norway_formigal" ? { ...source, status: "error", reason: "HTTP 503 during latest retrieval" } : source
  );
  data.reliability.forecast.status = "error";
  data.reliability.forecast.reason = "Latest provider retrieval errors remain visible for: Formigal.";
  data.forecast.status = "ERROR";
  data.alerts.status = "EVALUATED";
  data.alerts.alerts = [{
    id: "Formigal-WIND-24H", area: "Formigal", type: "WIND_GUST_24H",
    value_kmh: 72, threshold_kmh: 60, source: "MET Norway Locationforecast 2.0",
    severity: "SCREENING", horizon: "24h",
    window_start_utc: generated, window_end_utc: "2026-12-23T00:00:00Z"
  }];
  const html = fs.readFileSync(path.resolve(__dirname, "../../mvp/index.html"), "utf8");
  await page.route("**/", route => route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html }));
  await page.route("**/api/contracts", route => route.fulfill({ status: 503, body: "static fixture" }));
  await page.route("**/data/*.json", route => {
    const name = path.basename(new URL(route.request().url()).pathname, ".json");
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data[name]) });
  });

  await page.goto("/");
  await expect(page.locator("#cockpit-status")).toContainText("Disponible con advertencias");
  await page.locator('[data-tab="trust"]').click();
  await expect(page.locator("#trust-data")).toContainText("HTTP 503 during latest retrieval");
  await page.locator('[data-tab="forecast"]').click();
  await expect(page.locator("#forecast-data")).toContainText("Caché vigente");
  await page.locator('[data-tab="alerts"]').click();
  await expect(page.locator("#alerts-data")).toContainText("Formigal");
  await expect(page.locator("#alerts-data")).toContainText("Registrar decisión");
  await expect(page.locator("#alerts-data")).toContainText("Última consulta fallida; se conserva el último modelo aún vigente para: Formigal.");
});
