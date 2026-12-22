const { test, expect } = require("@playwright/test");

const metNorwayPayload = {
  status: "AVAILABLE",
  resort: "formigal",
  rows: [
    { time: "2026-12-22T00:00:00+00:00", temperature_c: -4.5, wind_kmh: 36, wind_gust_kmh: 54,
      precipitation_mm: 1.2, precipitation_period_hours: 1, precipitation_probability_pct: 80, symbol_code: "snow" },
    { time: "2026-12-22T06:00:00+00:00", temperature_c: -3.0, wind_kmh: 30, wind_gust_kmh: 45,
      precipitation_mm: 3.0, precipitation_period_hours: 6, precipitation_probability_pct: 70, symbol_code: "snow" },
    { time: "2026-12-22T12:00:00+00:00", temperature_c: 0.5, wind_kmh: 18, wind_gust_kmh: 27,
      precipitation_mm: 0.4, precipitation_period_hours: 6, precipitation_probability_pct: 30, symbol_code: "cloudy" },
    { time: "2026-12-23T00:00:00+00:00", temperature_c: -5.0, wind_kmh: 22, wind_gust_kmh: 35,
      precipitation_mm: 2.0, precipitation_period_hours: 6, precipitation_probability_pct: 60, symbol_code: "snow" },
    { time: "2026-12-24T00:00:00+00:00", temperature_c: -6.0, wind_kmh: 25, wind_gust_kmh: 40,
      precipitation_mm: 0.0, precipitation_period_hours: 6, precipitation_probability_pct: 10, symbol_code: "clearsky" }
  ],
  metadata: {
    source_id: "MET_NORWAY_LOCATIONFORECAST_2_0",
    source_url: "https://api.met.no/weatherapi/locationforecast/2.0/complete",
    attribution: "Data from MET Norway (CC BY 4.0)",
    license: "CC BY 4.0 / NLOD 2.0",
    source_updated_at: "2026-12-22T00:00:00+00:00",
    retrieved_at: "2026-12-22T00:05:00+00:00",
    source_age_seconds: 300,
    provider_grid_point: { latitude: 42.7625, longitude: -0.3928, altitude_m: 1800 },
    grid_point_status: "available",
    horizon_hours: 48,
    row_count: 49,
    model_engine_input: false
  }
};

async function openAppWithApiFailure(page) {
  await page.route("https://**/*", route => route.abort());
  await page.route("**/api/**", route => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: "CI fixture" })
  }));
  await page.route("**/ready**", route => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: "CI fixture" })
  }));
}

test("MET Norway independent forecast is attributed and interval precipitation stays explicit", async ({ page }) => {
  await openAppWithApiFailure(page);
  await page.route("**/api/v1/weather/met-norway*", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(metNorwayPayload)
  }));

  await page.goto("/");
  await expect(page.locator("#met-norway-status")).toContainText("Previsión disponible para Formigal");
  await expect(page.locator("#met-norway-list")).toContainText("3.0 mm / 6 h");
  await expect(page.locator("#met-norway-list")).toContainText("Viento / racha");
  await expect(page.locator("#met-norway-updated")).toContainText("Data from MET Norway (CC BY 4.0)");
  await expect(page.locator("#met-norway-updated")).toContainText("cota de celda: 1800 m (no cota de pista)");
  await expect(page.locator("#met-norway-title")).toContainText("Previsión independiente");
  await expect(page.locator(".met-norway-forecast")).toContainText("No alimenta el motor físico experimental");
});

test("MET Norway panel requests Panticosa independently when resort changes", async ({ page }) => {
  await openAppWithApiFailure(page);
  await page.route("**/api/v1/weather/met-norway*", route => {
    const url = new URL(route.request().url());
    const resort = url.searchParams.get("resort");
    const payload = {
      ...metNorwayPayload,
      resort,
      rows: metNorwayPayload.rows.slice(0, 2),
    };
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(payload)
    });
  });

  await page.goto("/");
  await page.locator("#resort").selectOption("panticosa");
  await expect(page.locator("#met-norway-status")).toContainText("Previsión disponible para Panticosa");
});

test("MET Norway outage is shown as unavailable and never filled with synthetic values", async ({ page }) => {
  await openAppWithApiFailure(page);
  await page.route("**/api/v1/weather/met-norway*", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      status: "UNAVAILABLE", resort: "formigal", rows: [],
      metadata: { source_id: "MET_NORWAY_LOCATIONFORECAST_2_0", error_code: "ConnectError" }
    })
  }));

  await page.goto("/");
  await expect(page.locator("#met-norway-status")).toContainText("Fuente no disponible");
  await expect(page.locator("#met-norway-list")).toContainText("No hay pasos de previsión verificables");
  await expect(page.locator("#met-norway-list")).not.toContainText("Synthetic");
});
