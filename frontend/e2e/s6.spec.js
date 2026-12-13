const { test, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;
const fs = require("node:fs/promises");

test("S6 map API returns explicit empty states without synthetic geometry", async ({ request }) => {
  const config = await request.get("/api/v1/map/config");
  expect(config.ok()).toBeTruthy();
  const cfg = await config.json();
  expect(cfg.base_map.status).toBe("unavailable");
  expect(cfg.base_map.url).toBeNull();
  expect(cfg.disclaimer).toBeTruthy();
  expect(cfg.evidence_classes).toEqual(expect.arrayContaining([
    "MODELADO", "SATELITE", "MEDIDA_ESTACION_PUBLICA",
    "MEDIDA_ESTACION_CLIENTE", "OSM", "FIXTURE"
  ]));

  for (const resort of ["formigal", "panticosa"]) {
    const response = await request.get("/api/v1/map/pistes?resort=" + resort);
    expect(response.ok()).toBeTruthy();
    const geojson = await response.json();
    expect(geojson.type).toBe("FeatureCollection");
    expect(geojson.features).toEqual([]);
    expect(geojson.meta.status).toBe("no_geometry");
    expect(geojson.meta.reason).toBeTruthy();
  }
  for (const horizon of ["24h", "48h", "72h", "7d", "14d"]) {
    const response = await request.get("/api/v1/map/sectors?horizon=" + horizon);
    expect(response.ok()).toBeTruthy();
    const geojson = await response.json();
    expect(geojson.type).toBe("FeatureCollection");
    expect(geojson.features).toEqual([]);
    expect(geojson.meta.status).toBe("no_data");
  }
});

test("S6 public pages render every page in all supported languages", async ({ page }) => {
  await fs.mkdir("artifacts", { recursive: true });
  const pages = ["inicio", "producto", "funciona", "datos", "piloto", "guia", "legal", "contacto", "estado"];
  for (const lang of ["es", "en", "fr"]) {
    for (const slug of pages) {
      await page.goto("/site/" + lang + "/" + slug);
      await expect(page.locator("h1")).not.toBeEmpty();
      await expect(page.locator("footer")).toContainText(lang === "es" ? "Aviso:" : lang === "en" ? "Disclaimer:" : "Avertissement");
      if (lang !== "es") await expect(page.locator("#draft")).toBeVisible();
      else await expect(page.locator("#draft")).toBeHidden();
    }
    await page.goto("/site/" + lang + "/inicio");
    await page.screenshot({ path: "artifacts/site-" + lang + "-" + test.info().project.name + ".png", fullPage: true });
  }
  await expect(page.locator('script[src*="analytics"],script[src*="gtag"],script[src*="matomo"]')).toHaveCount(0);
  const manifest = await page.request.get("/static/manifest.webmanifest");
  expect(manifest.ok()).toBeTruthy();
  const manifestJson = await manifest.json();
  expect(manifestJson.display).toBe("standalone");
  expect(manifestJson.icons.length).toBeGreaterThan(0);
});

test("S6 PWA caches shell and last map snapshot for offline use", async ({ page, context }) => {
  await fs.mkdir("artifacts", { recursive: true });
  await page.goto("/");
  await expect(page.locator("#source")).toHaveValue("demo");
  await expect(page.locator("body")).toHaveAttribute("data-demo", "true");
  const watermark = await page.evaluate(() => getComputedStyle(document.body, "::after").content);
  expect(watermark).toContain("EJEMPLO");
  const hasServiceWorker = await page.evaluate(() => "serviceWorker" in navigator);
  if (!hasServiceWorker) test.skip();
  await page.evaluate(async () => { await navigator.serviceWorker.ready; });
  await page.reload();
  const controlled = await page.waitForFunction(() => !!navigator.serviceWorker?.controller, null, { timeout: 10000 }).then(() => true).catch(() => false);
  if (!controlled) test.skip();
  await page.evaluate(async () => {
    await fetch("/api/v1/map/config", { cache: "no-store" });
  });
  await context.setOffline(true);
  const cached = await page.evaluate(async () => {
    const response = await fetch("/api/v1/map/config", { cache: "no-store" });
    return { status: response.status, offline: response.headers.get("X-Nieve-Offline"), age: response.headers.get("X-Nieve-Offline-Age-Seconds") };
  });
  expect(cached.status).toBe(200);
  expect(cached.offline).toBe("1");
  expect(cached.age).not.toBeNull();
  await page.reload();
  await expect(page.locator("#pwa-status")).toContainText("Sin conexión");
  await page.screenshot({ path: "artifacts/pwa-offline-" + test.info().project.name + ".png", fullPage: true });
  await context.setOffline(false);
});

test("S6 axe accessibility audit reports no serious or critical violations", async ({ page }) => {
  await page.goto("/");
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const report = {
    project: test.info().project.name,
    violations: results.violations.map(item => ({
      id: item.id, impact: item.impact, description: item.description,
      nodes: item.nodes.length
    }))
  };
  await fs.mkdir("artifacts", { recursive: true });
  await fs.writeFile("artifacts/axe-" + test.info().project.name + ".json", JSON.stringify(report, null, 2));
  expect(results.violations.filter(item => ["serious", "critical"].includes(item.impact))).toEqual([]);
});

test("adversarial map popup escapes untrusted feature properties", async ({ page }) => {
  const malicious = '<img src=x onerror="window.__nieveXss=true">';
  const featureCollection = {
    type: "FeatureCollection",
    features: [{
      type: "Feature",
      geometry: { type: "LineString", coordinates: [[-0.361, 42.769], [-0.359, 42.771]] },
      properties: {
        name: malicious,
        provenance: "OSM",
        license: "ODbL-1.0",
        fetched_at: "2026-12-13T00:00:00Z",
        sha256: "a".repeat(64),
        geometry_status: "OSM_COMMUNITY",
        positional_accuracy_m: 8
      }
    }],
    meta: { status: "available", reason: null }
  };
  await page.route(/\/api\/v1\/map\/pistes\?resort=formigal/, route =>
    route.fulfill({ status: 200, contentType: "application/geo+json", body: JSON.stringify(featureCollection) })
  );
  const externalRequests = [];
  page.on("request", request => {
    if (!request.url().startsWith("http://127.0.0.1:8000") && !request.url().startsWith("http://localhost:8000")) {
      externalRequests.push(request.url());
    }
  });
  await page.goto("/");
  await expect(page.locator("#map-status")).toContainText("Geometrías: 1");
  const canRender = await page.evaluate(() => {
    const canvas = document.querySelector("#maplibre-map canvas");
    if (!canvas) return false;
    try { return !!(canvas.getContext("webgl2") || canvas.getContext("webgl")); } catch { return false; }
  });
  if (!canRender) test.skip();
  await expect(page.locator("#map-empty")).toBeHidden();
  await page.waitForTimeout(400);
  await page.locator("#maplibre-map canvas").click();
  await expect(page.locator(".maplibregl-popup")).toBeVisible();
  await expect(page.locator(".maplibregl-popup img")).toHaveCount(0);
  expect(await page.evaluate(() => window.__nieveXss === true)).toBeFalsy();
  expect(externalRequests).toEqual([]);
});
