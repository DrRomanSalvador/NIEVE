const { test, expect } = require("@playwright/test");

const avalanchePayload = {
  source: "ARAGON_AVALANCHE_BULLETIN",
  source_url: "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml",
  source_homepage: "https://aludes.aragon.es/",
  format: "CAAML_XML",
  fetched_at: "2026-12-22T09:00:00+01:00",
  status: "AVAILABLE",
  scope: "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
  bulletins: [{
    validity: { start: "2026-12-22T06:00:00Z", end: "2026-12-23T06:00:00Z" },
    danger_ratings: [
      { danger_level: "3", elevation_refs: ["ElevationRange_2300Hi"], aspect_refs: [] },
      { danger_level: "2", elevation_refs: ["ElevationRange_2300Lo"], aspect_refs: ["AspectRange_N", "AspectRange_NE"] }
    ],
    avalanche_problems: [{
      problem_type: "wind slab",
      elevation_refs: ["ElevationRange_2300Hi"],
      aspect_refs: ["AspectRange_N"],
      size: "2"
    }],
    region_refs: ["ARAGON_REGION_01"]
  }],
  limitations: ["regional expert avalanche forecast; not a piste-specific hazard assessment"]
};

async function openApp(page) {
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

test("official Aragón avalanche bulletin preserves categorical levels and source references", async ({ page }) => {
  await openApp(page);
  await page.route("**/api/v1/avalanche/aragon", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(avalanchePayload)
  }));

  await page.goto("/");
  await expect(page.locator("#official-avalanche-status")).toContainText("1 registro(s) regional(es)");
  await expect(page.locator("#official-avalanche-list")).toContainText("Nivel 3 · Notable");
  await expect(page.locator("#official-avalanche-list")).toContainText("Nivel 2 · Limitado");
  await expect(page.locator("#official-avalanche-list")).toContainText("ElevationRange_2300Hi");
  await expect(page.locator("#official-avalanche-list")).toContainText("AspectRange_N");
  await expect(page.locator("#official-avalanche-list")).toContainText("wind slab");
  await expect(page.locator("#official-avalanche-list")).toContainText("tamaño publicado: 2");
  await expect(page.locator("#official-avalanche-updated a")).toHaveAttribute(
    "href", "https://www.aemet.es/es/conocermas/montana/detalles/escala_peligro_aludes"
  );
  await expect(page.locator("#official-avalanche-title")).toContainText("Aragón");
  await expect(page.locator("#official-avalanche-list a")).toHaveAttribute("href", "https://aludes.aragon.es/");
  await expect(page.locator(".official-avalanche")).toContainText("no evalúa una ladera o pista");
  await expect(page.locator(".official-avalanche")).toContainText("La reutilización comercial requiere autorización escrita");
});

test("missing or unavailable avalanche bulletin is unknown, never danger level one", async ({ page }) => {
  await openApp(page);
  await page.route("**/api/v1/avalanche/aragon", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      status: "NO_USABLE_BULLETIN_CONTENT",
      scope: "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
      fetched_at: "2026-12-22T09:00:00+01:00",
      bulletins: []
    })
  }));

  await page.goto("/");
  await expect(page.locator("#official-avalanche-status")).toContainText("peligro es DESCONOCIDO");
  await expect(page.locator("#official-avalanche-status")).toContainText("no se interpreta como nivel 1");
  await expect(page.locator("#official-avalanche-list")).not.toContainText("Nivel 1");
});



test("commercial mode disables Aragón bulletin until written reuse permission exists", async ({ page }) => {
  await openApp(page);
  await page.route("**/api/v1/avalanche/aragon", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      status: "DISABLED",
      error_code: "COMMERCIAL_REUSE_PERMISSION_REQUIRED",
      fetched_at: "2026-12-22T09:00:00+01:00",
      source_homepage: "https://aludes.aragon.es/",
      license_reference: "https://aludes.aragon.es/aviso-legal/",
      bulletins: []
    })
  }));

  await page.goto("/");
  await expect(page.locator("#official-avalanche-status")).toContainText("Fuente deshabilitada en modo comercial");
  await expect(page.locator("#official-avalanche-status")).toContainText("peligro es DESCONOCIDO");
  await expect(page.locator("#official-avalanche-list")).not.toContainText("Nivel 1");
  await expect(page.locator("#official-avalanche-list a")).toHaveAttribute("href", "https://aludes.aragon.es/");
});
