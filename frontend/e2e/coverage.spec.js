const { test, expect } = require("@playwright/test");

test("S9i declares Formigal and Panticosa catalogue coverage without claiming completeness", async ({ page }) => {
  await page.route("**/api/**", route => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "CI fixture: endpoint not mocked" }) }));
  await page.route("**/ready**", route => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "CI fixture" }) }));
  await page.route("https://**/*", route => route.abort());
  await page.route("**/api/pistes", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify([
      { id: "for-001", resort: "formigal", sector: "Tres Hombres–Sextas", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" },
      { id: "for-002", resort: "formigal", sector: "Anayet", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" },
      { id: "pan-001", resort: "panticosa", sector: "Petrosos", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" }
    ])
  }));
  await page.goto("/");
  await expect(page.locator("#coverage-status")).toContainText("Formigal: 2 sectores, 2 pistas registradas.");
  await expect(page.locator("#coverage-status")).toContainText("Panticosa: incluida — 1 sector, 1 pista registrada.");
  await expect(page.locator("#coverage-gaps")).toContainText("Inventario oficial completo y vigente: cotejo no verificado");
  await expect(page.locator("#coverage-gaps")).toContainText("Geometría GPS individual no verificada: 3 de 3");
  await expect(page.locator("#coverage-gaps")).toContainText("Cotas individuales no verificadas: 3 de 3");
  await expect(page.locator("#coverage-gaps")).toContainText("Longitudes de pista no verificadas: 3 de 3");
  await expect(page.locator("#coverage-gaps")).toContainText("Estado oficial de apertura/cierre: fuente operativa no conectada");
  await expect(page.locator("#coverage-provenance")).toContainText("no certifica que el inventario esté completo");
  await expect(page.locator("#coverage-status")).not.toContainText("cobertura completa");
});

test("S9i fails closed when catalogue endpoint is unavailable", async ({ page }) => {
  await page.route("**/api/pistes", route => route.abort());
  await page.goto("/");
  await expect(page.locator("#coverage-status")).toContainText("Cobertura no verificable");
  await expect(page.locator("#coverage-status")).toContainText("No se declara cobertura completa");
});
