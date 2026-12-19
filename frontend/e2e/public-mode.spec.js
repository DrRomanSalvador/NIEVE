const { test, expect } = require("@playwright/test");

test("production public mode is selected from API health and is not labelled synthetic", async ({ page }) => {
  await page.route("**/api/health", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ status: "ok", mode: "public", build_sha: "0123456789abcdef0123456789abcdef01234567" })
  }));
  await page.route("**/api/pilot/live-aramon", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ commercial_mode_enabled: false })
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
      mode: "public", model_version: "test",
      weather_provenance: { source: "open_meteo_public", synthetic: false, stale: false },
      snow_observation: null, snow_report_provenance: { stale: true },
      initial_state: { kind: "synthetic" }, result: { horizons: {} },
      piste_geospatial: {}, explanatory_factors: {}
    })
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ items: [], total_alert_records: 0, piste_predictions: [] })
  }));

  await page.goto("/");
  await expect(page.locator("#source")).toHaveValue("public");
  await expect(page.locator('#source option[value="public"]')).toBeEnabled();
  await expect(page.locator('#source option[value="open_meteo"]')).toHaveAttribute("disabled", "");
  await expect(page.locator("#source-label")).toHaveText("Open-Meteo público");
});


test("commercial pilot blocks Open-Meteo Free and keeps the model in labelled demo mode", async ({ page }) => {
  await page.route("**/api/health", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ status: "ok", mode: "public", build_sha: "0123456789abcdef0123456789abcdef01234567" })
  }));
  await page.route("**/api/pilot/live-aramon", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ commercial_mode_enabled: true })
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
    body: JSON.stringify({ mode: "demo", model_version: "test", weather_provenance: { source: "synthetic_demo", synthetic: true }, result: { horizons: {} } })
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ items: [], total_alert_records: 0, piste_predictions: [] })
  }));

  await page.goto("/?mode=public");
  await expect(page.locator("#source")).toHaveValue("demo");
  await expect(page.locator('#source option[value="public"]')).toBeDisabled();
});
