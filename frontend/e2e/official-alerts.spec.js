const { test, expect } = require("@playwright/test");

const officialPayload = {
  source_id: "AEMET_METEOALERTA_CAP",
  status: "AVAILABLE",
  scope: "PIRINEO_OSCENSE_HUESCA",
  fetched_at: "2026-12-22T09:00:00+01:00",
  active_count: 1,
  served_from_cache: false,
  alerts: [{
    identifier: "cap-fixture-001",
    headline: "Aviso de nevadas en el Pirineo oscense",
    event: "Nevadas",
    severity: "Severe",
    urgency: "Immediate",
    certainty: "Likely",
    effective: "2026-12-22T09:00:00+01:00",
    onset: "2026-12-22T10:00:00+01:00",
    expires: "2026-12-22T20:00:00+01:00",
    areas: ["Pirineo oscense"],
    description: "Precipitación en forma de nieve en el ámbito publicado.",
    instruction: "Consulte la información oficial y extreme la precaución.",
    url: "https://www.aemet.es/es/eltiempo/prediccion/avisos"
  }],
  scheduled_alerts: [{
    identifier: "cap-fixture-002",
    headline: "Aviso programado de viento",
    event: "Viento",
    severity: "Moderate",
    urgency: "Future",
    certainty: "Likely",
    effective: "2026-12-22T11:00:00+01:00",
    onset: "2026-12-22T13:00:00+01:00",
    expires: "2026-12-22T20:00:00+01:00",
    areas: ["Pirineo oscense"],
    description: "Aviso futuro.",
    url: "https://www.aemet.es/es/eltiempo/prediccion/avisos"
  }]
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

test("official AEMET CAP alert is visible, attributed and separate from model alerts", async ({ page }) => {
  await openAppWithApiFailure(page);
  await page.route("**/api/v1/alerts/official", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(officialPayload)
  }));

  await page.goto("/");
  await expect(page.locator("#official-alert-status")).toContainText("1 aviso(s) CAP activo(s)");
  await expect(page.locator("#official-alert-list")).toContainText("Aviso de nevadas en el Pirineo oscense");
  await expect(page.locator("#official-alert-list")).toContainText("Severa");
  await expect(page.locator("#official-alert-list")).toContainText("Inmediata");
  await expect(page.locator("#official-alert-list")).toContainText("Probable");
  await expect(page.locator("#official-alert-list")).toContainText("Consulte la información oficial");
  await expect(page.locator("#official-alert-status")).toContainText("1 programado(s)");
  await expect(page.locator("#official-alert-list")).toContainText("Avisos programados · todavía no activos");
  await expect(page.locator("#official-alert-list")).toContainText("PROGRAMADO");
  await expect(page.locator("#official-alert-list a")).toHaveCount(2);
  await expect(page.locator("#official-alert-list a").first()).toHaveAttribute("href", officialPayload.alerts[0].url);
  await expect(page.locator("#official-alerts-title")).toContainText("AEMET");
  await expect(page.locator(".model-alerts-heading")).toContainText("Alertas del modelo experimental");
  await expect(page.locator("#official-alert-status")).toContainText("no demuestra ausencia de riesgo");
});

test("official feed failure is shown as unknown, never as zero active alerts", async ({ page }) => {
  await openAppWithApiFailure(page);
  await page.route("**/api/v1/alerts/official", route => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: "provider unavailable" })
  }));

  await page.goto("/");
  await expect(page.locator("#official-alert-status")).toContainText("estado actual de AEMET es desconocido");
  await expect(page.locator("#official-alert-status")).not.toContainText("0 aviso");
  await expect(page.locator("#official-alert-list")).toContainText("No hay una respuesta anterior utilizable");
});

test("untrusted CAP message text is escaped and non-AEMET links are not rendered", async ({ page }) => {
  await openAppWithApiFailure(page);
  const hostile = {
    ...officialPayload,
    scheduled_alerts: [],
    alerts: [{
      ...officialPayload.alerts[0],
      headline: "<img src=x onerror=alert(1)>",
      description: "<script>window.__cap_xss = true</script>",
      url: "javascript:alert(1)"
    }]
  };
  await page.route("**/api/v1/alerts/official", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(hostile)
  }));

  await page.goto("/");
  await expect(page.locator("#official-alert-list")).toContainText("<img src=x onerror=alert(1)>");
  await expect(page.locator("#official-alert-list img")).toHaveCount(0);
  await expect(page.locator("#official-alert-list script")).toHaveCount(0);
  await expect(page.locator("#official-alert-list a")).toHaveCount(0);
  expect(await page.evaluate(() => window.__cap_xss)).toBeUndefined();
});
