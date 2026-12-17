const { test, expect } = require("@playwright/test");

test("missing production snow anchor renders unavailable values, never numeric zero", async ({ page }) => {
  await page.route("**/api/health", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ status: "ok", mode: "public", build_sha: "0123456789abcdef0123456789abcdef01234567" })
  }));
  await page.route("**/api/metadata", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ forecast_mode: "public", commercial_forecast_configured: false })
  }));
  await page.route("**/ready", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ status: "ready" })
  }));
  await page.route("**/api/pistes**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify([{ id: "for-001", resort: "formigal", sector: "Anayet", name: "Pista de prueba", difficulty: "blue" }])
  }));
  await page.route("**/api/predictions/**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({
      mode: "public",
      model_version: "test",
      weather_provenance: { source: "open_meteo_public", synthetic: false, stale: false },
      snow_observation: null,
      snow_report_provenance: { stale: true, is_live: false },
      snow_initial_state: { source: "missing", data_type: "missing", synthetic: false },
      initial_state: { kind: "missing", anchor_source: null, anchor_date: null },
      result: {
        model_version: "test",
        initial_swe_status: "missing_fresh_sector_observation",
        initial_snow_depth_cm: { p10: null, p50: null, p90: null },
        horizons: {
          "24h": {
            swe_mm: { p10: null, p50: null, p90: null },
            snow_depth_cm: { p10: null, p50: null, p90: null },
            liquid_water_drainage_mm: { p10: null, p50: null, p90: null },
            physical_continuity_probability: null,
            ros_risk_probability: null,
            uncertainty: "not_evaluable",
            ensemble_members: null
          }
        }
      },
      piste_geospatial: {},
      explanatory_factors: {}
    })
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ items: [], total_alert_records: 0, piste_predictions: [] })
  }));

  await page.goto("/");
  await expect(page.locator("#source")).toHaveValue("public");
  await expect(page.locator("#prediction")).toContainText(
    "Sin observaciones que fijen el manto de partida: no se muestran valores absolutos"
  );
  await expect(page.locator("#prediction")).toContainText("Sin indicador");
  await expect(page.locator("#prediction")).toContainText("No disponible");
  await expect(page.locator("#prediction")).not.toContainText("0.0 cm");
  await expect(page.locator("#prediction")).not.toContainText("0.0–0.0");
  await expect(page.locator("#prediction")).not.toContainText("Por debajo del umbral de cribado");
});
