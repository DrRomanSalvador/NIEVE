import { test, expect } from "@playwright/test";

test("MET Norway panel displays provider-native forecast for the selected resort", async ({ page }) => {
  const requested = [];
  await page.route("**/api/weather/metno**", async route => {
    const url = new URL(route.request().url());
    const resort = url.searchParams.get("resort") || "formigal";
    requested.push(resort);
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        resort,
        status: "LIVE",
        source: "MET Norway Locationforecast 2.0",
        model_source: "ECMWF HRES global forecast distributed by MET Norway",
        model_grid_resolution_km: 9,
        temporal_resolution: "provider_native_hourly_then_6h",
        provider_updated_at: "2026-12-24T13:14:53Z",
        age_seconds: 120,
        timeseries_count: 2,
        attribution: "Weather data © MET Norway, Locationforecast 2.0, CC BY 4.0",
        points: [
          { time: "2026-12-24T16:00:00Z", air_temperature_c: -2.5,
            precipitation_amount_mm: 1.4, precipitation_period_hours: 1,
            wind_speed_ms: 5.2, relative_humidity_pct: 81, cloud_area_fraction_pct: 90 },
          { time: "2026-12-24T17:00:00Z", air_temperature_c: -3,
            precipitation_amount_mm: 4.8, precipitation_period_hours: 6,
            wind_speed_ms: 6, relative_humidity_pct: 85, cloud_area_fraction_pct: 95 },
          { time: "2026-12-24T23:00:00Z", air_temperature_c: -4,
            precipitation_amount_mm: 8.6, precipitation_period_hours: 12,
            wind_speed_ms: 7, relative_humidity_pct: 88, cloud_area_fraction_pct: 98 }
        ]
      })
    });
  });

  await page.goto("/?mode=demo");
  await page.locator('a[href="#data-tab"]').click();
  await expect(page.locator("#metno-forecast-summary")).toContainText("Formigal");
  await expect(page.locator("#metno-forecast-summary")).toContainText("LIVE");
  await expect(page.locator("#metno-forecast-rows")).toContainText("1.4 mm / 1 h");
  await expect(page.locator("#metno-forecast-rows")).toContainText("4.8 mm / 6 h");
  await expect(page.locator("#metno-forecast-rows")).toContainText("8.6 mm / 12 h");
  await expect(page.locator("#metno-forecast-provenance")).toContainText("ECMWF HRES");

  await page.locator("#resort").selectOption("panticosa");
  await expect.poll(() => requested.includes("panticosa")).toBe(true);
  await expect(page.locator("#metno-forecast-summary")).toContainText("Panticosa");
});
