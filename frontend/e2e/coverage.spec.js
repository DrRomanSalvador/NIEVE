const { test, expect } = require("@playwright/test");

test("RC1 Formigal-only scope excludes Panticosa without verified per-piste elevations", async ({ page }) => {
  await page.route("https://**/*", route => route.abort());
  await page.route("**/api/**", route => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "CI fixture" }) }));
  await page.route("**/ready**", route => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "CI fixture" }) }));
  await page.route("**/api/pistes*", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify([
      { id: "for-001", resort: "formigal", sector: "Tres Hombres–Sextas", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" },
      { id: "for-002", resort: "formigal", sector: "Anayet", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" },
      { id: "pan-001", resort: "panticosa", sector: "Petrosos", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" }
    ])
  }));
  await page.goto("/");
  await expect(page.locator("#coverage-status")).toContainText("Formigal: 2 sectores y 2 registros del catálogo.");
  await expect(page.locator("#coverage-status")).not.toContainText("Panticosa");
  await expect(page.locator("#coverage-gaps")).toContainText("Panticosa: no incluida en esta versión");
  await expect(page.locator("#coverage-gaps")).toContainText("Geometría GPS individual no verificada: 2 de 2");
  await expect(page.locator("#coverage-gaps")).toContainText("Cotas individuales no verificadas: 2 de 2");
  await expect(page.locator("#coverage-gaps")).toContainText("Longitudes de pista no verificadas: 2 de 2");
  await expect(page.locator("#coverage-provenance")).toContainText("no verificados");
});

test("RC1 fails closed when the Formigal catalogue is unavailable", async ({ page }) => {
  await page.route("**/api/pistes*", route => route.abort());
  await page.goto("/");
  await expect(page.locator("#coverage-status")).toContainText("Cobertura no verificable");
  await expect(page.locator("#coverage-status")).not.toContainText("inventario completo");
});
