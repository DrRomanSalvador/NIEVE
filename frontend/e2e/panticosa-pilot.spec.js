const { test, expect } = require("@playwright/test");

test.beforeEach(({}, testInfo) => {
  test.skip(testInfo.project.name !== "chromium-desktop", "Pilot resort switching is exercised on the Chromium desktop acceptance target.");
});

test("Panticosa is selectable and loads only its own piste inventory", async ({ page }) => {
  const requestedResorts = [];
  const predictionRequests = [];
  const alertRequests = [];
  const horizons = Object.fromEntries(["24h", "48h", "72h", "7d", "14d"].map(key => [key, {
    physical_continuity_probability: 0.8,
    ros_risk_probability: 0.1,
    swe_mm: { p10: 100, p90: 120 },
    snow_depth_cm: { p10: 40, p50: 45, p90: 50 },
    liquid_water_drainage_mm: { p50: 0 },
    uncertainty: "fixture",
    ensemble_members: 1
  }]));
  const predictionPayload = {
    mode: "demo",
    model_version: "0.6.1",
    forecast_provider: "synthetic_demo",
    weather_provenance: { source: "fixture", provenance_status: "valid" },
    weather_snapshot_id: "fixture-snapshot",
    snow_observation: null,
    initial_state: { kind: "synthetic", anchor_source: null, anchor_date: null },
    result: { model_version: "0.6.1", initial_snow_depth_cm: { p50: 40 }, horizons }
  };

  await page.route("**/ready**", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ status: "ready" })
  }));
  await page.route("**/api/pistes**", route => {
    const url = new URL(route.request().url());
    const resort = url.searchParams.get("resort") || "formigal";
    requestedResorts.push(resort);
    const piste = resort === "panticosa"
      ? { id: "pan-102", resort: "panticosa", sector: "Sabocos", name: "Cuartalé", difficulty: "blue" }
      : { id: "for-001", resort: "formigal", sector: "Anayet", name: "Anayet", difficulty: "blue" };
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify([piste]) });
  });
  await page.route("**/api/predictions/**", route => {
    predictionRequests.push(route.request().url());
    return route.fulfill({
      status: 200, contentType: "application/json", body: JSON.stringify(predictionPayload)
    });
  });
  await page.route("**/api/alerts**", route => {
    alertRequests.push(route.request().url());
    return route.fulfill({
      status: 200, contentType: "application/json",
      body: JSON.stringify({ items: [], total_alert_records: 0, piste_predictions: [] })
    });
  });

  await page.goto("/?mode=demo");
  await expect(page.locator("#pistes .piste").first()).toBeVisible();
  await page.locator("#resort").selectOption("panticosa");

  await expect(page.locator("#pistes .piste").first()).toContainText("Cuartalé");
  await expect(page.locator("#sector-label")).toContainText("PANTICOSA · Sabocos");
  await expect(page.locator("#map-title")).toHaveText("Sectores de Panticosa");
  expect(requestedResorts).toContain("panticosa");
  await expect(page.locator("#count")).toContainText("1");
  await expect.poll(() => predictionRequests.some(url => url.includes("/api/predictions/pan-102") && url.includes("mode=demo"))).toBe(true);
  await expect.poll(() => alertRequests.some(url => url.includes("resort=panticosa") && url.includes("mode=demo"))).toBe(true);
  await expect(page.locator("#prediction")).not.toContainText("Panticosa sin cobertura meteorológica configurada.");
});

test("Panticosa Sentinel-2 query uses its own geographic discovery window", async ({ page }) => {
  let requested;
  await page.route("**/api/v1/satellite/sentinel2/public-snow-cover**", async route => {
    requested = new URL(route.request().url());
    await route.fulfill({
      status: 200, contentType: "application/json",
      body: JSON.stringify({ status: "NO_SCENES", candidate_count: 0, notice: "No public scene in the requested window." })
    });
  });
  await page.goto("/");
  await page.locator("#resort").selectOption("panticosa");
  await page.locator('a[href="#data-tab"]').click();
  await page.locator("#sentinel2-public-snow-cover").click();
  await expect(page.locator("#sentinel2-public-snow-cover-results")).toContainText("No public scene in the requested window.");
  expect(requested).not.toBeUndefined();
  expect(requested.searchParams.get("west")).toBe("-0.34");
  expect(requested.searchParams.get("south")).toBe("42.64");
  expect(requested.searchParams.get("east")).toBe("-0.2");
  expect(requested.searchParams.get("north")).toBe("42.76");
});


test("Panticosa Bachimaña historical summaries are visible and explicitly non-live", async ({ page }) => {
  await page.route("**/api/v1/observations/saih/telenivometer-historical-summaries", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({
      source_capture: { live_access_verified_by_ci: false },
      stations: [{
        station_id: "N004", station_name: "Bachimaña", municipality: "Panticosa",
        coordinates_source: { elevation_m: 2220, datum_or_epsg: "ETRS89 / UTM zone 30N (EPSG:25830)" },
        periods: [{
          period_label: "Año anterior (2025)",
          snow_depth_cm: { mean: 98, maximum: 187 },
          swe_mm: { mean: 173.56, maximum: 614.8 },
          quality_flags: ["SUMMARY_ONLY_NO_RAW_TIME_SERIES"]
        }]
      }],
      limitations: ["These statistics are measured sensor summaries, but they are not raw time series."]
    })
  }));
  await page.goto("/");
  await page.locator('a[href="#data-tab"]').click();
  await page.locator("#saih-telenivometer-historicals").click();
  const result = page.locator("#saih-telenivometer-historical-results");
  await expect(result).toContainText("Bachimaña");
  await expect(result).toContainText("98 / 187 cm");
  await expect(result).toContainText("no es una consulta live");
  await expect(result).toContainText("SUMMARY_ONLY_NO_RAW_TIME_SERIES");
});
