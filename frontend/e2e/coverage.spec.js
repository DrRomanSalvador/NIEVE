const { test, expect } = require("@playwright/test");

test("coverage disclosure reports both resorts and unverified per-piste fields", async ({ page }) => {
  await page.route("https://**/*", route => route.abort());
  await page.route("**/api/**", route => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ detail: "CI fixture" })
  }));
  await page.route("**/ready**", route => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ detail: "CI fixture" })
  }));
  await page.route(
    url => url.pathname === "/api/pistes" && url.searchParams.get("resort") === "formigal",
    route => route.fulfill({
      status: 200, contentType: "application/json",
      body: JSON.stringify([
        { id: "for-001", resort: "formigal", sector: "Tres Hombres–Sextas", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" },
        { id: "for-002", resort: "formigal", sector: "Anayet", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" }
      ])
    })
  );
  await page.route(
    url => url.pathname === "/api/pistes" && url.searchParams.get("resort") === "panticosa",
    route => route.fulfill({
      status: 200, contentType: "application/json",
      body: JSON.stringify([
        { id: "pan-001", resort: "panticosa", sector: "Petrosos", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" }
      ])
    })
  );

  await page.goto("/");
  await expect(page.locator("#coverage-status")).toContainText(
    "Inventario declarado: 3 pistas (2 Formigal; 1 Panticosa) en 3 sectores."
  );
  await expect(page.locator("#coverage-gaps")).toContainText(
    "Panticosa está incluida en el inventario declarado (1 pista); API meteorológica configurada, disponibilidad en vivo no verificada en esta vista."
  );
  await expect(page.locator("#coverage-gaps")).toContainText("Geometría GIS individual no verificada: 3 de 3 registros.");
  await expect(page.locator("#coverage-gaps")).toContainText("Cotas individuales no verificadas: 3 de 3 registros.");
  await expect(page.locator("#coverage-gaps")).toContainText("Longitudes de pista no verificadas: 3 de 3 registros.");
  await expect(page.locator("#coverage-provenance")).toContainText("no verificados");
});

test("coverage disclosure fails closed when a resort catalogue is unavailable", async ({ page }) => {
  await page.route("**/api/pistes*", route => route.abort());
  await page.goto("/");
  await expect(page.locator("#coverage-status")).toContainText("Cobertura no verificable");
  await expect(page.locator("#coverage-status")).not.toContainText("inventario completo");
});
