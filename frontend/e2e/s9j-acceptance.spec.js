const { test, expect } = require("@playwright/test");
const fs = require("node:fs/promises");

const horizons = Object.fromEntries(["24h", "48h", "72h", "7d", "14d"].map(key => [key, {
  physical_continuity_probability: 0.62,
  ros_risk_probability: 0.31,
  swe_mm: { p10: 90, p90: 115 },
  snow_depth_cm: { p10: 42, p50: 48, p90: 53 },
  liquid_water_drainage_mm: { p50: 2.5 },
  uncertainty: "CI_FIXTURE_NOT_OBSERVATION",
  ensemble_members: 500
}]));

const prediction = {
  mode: "demo",
  model_version: "0.6.1",
  forecast_provider: "synthetic_demo",
  weather_provenance: {
    source: "synthetic_demo", synthetic: true, provenance_status: "synthetic",
    fetched_at: "2026-12-14T08:00:00Z", ingested_at: "2026-12-14T08:00:00Z",
    snapshot_at: "2026-12-14T08:00:00Z", snapshot_id: "s9j-fixture-snapshot",
    capture_id: "s9j-fixture-capture"
  },
  snow_observation: null,
  snow_report_provenance: { stale: false },
  initial_state: { kind: "synthetic", anchor_source: null, anchor_date: null },
  piste_geospatial: { geometry_status: "SIN_GEOMETRIA_VERIFICADA" },
  explanatory_factors: {
    source: "CI_FIXTURE_ONLY",
    fetched_at: "2026-12-14T08:00:00Z",
    weather_cell_altitude_m: 1800,
    downscaling: { status: "BLOCKED_UNVERIFIED_PISTE_ELEVATION" },
    horizons: {
      "24h": {
        rain_total_mm: 3.2,
        hours_temperature_above_zero: 4,
        temperature_trend_c: 1.1,
        freezing_level_height_m_min: 1650,
        freezing_level_height_m_max: 1800,
        valid_time_start: "2026-12-14T08:00:00Z"
      }
    }
  },
  result: {
    model_version: "0.6.1",
    initial_snow_depth_cm: { p50: 50 },
    horizons
  }
};

function makePistes(count = 1) {
  return Array.from({ length: count }, (_, index) => ({
    id: "for-" + String(index + 1).padStart(3, "0"),
    resort: "formigal",
    sector: "Tres Hombres–Sextas",
    name: "Pista de prueba " + (index + 1),
    difficulty: "blue",
    geometry_status: "not_available",
    geometry_is_valid: false,
    elevation_status: "unverified_proxy",
    length_status: "not_available",
    provenance_status: "unverified_proxy"
  }));
}

async function setupApp(page, count = 1, commercialMode = false) {
  const pistes = makePistes(count);
  await page.route("https://**/*", route => route.abort());
  await page.route("**/api/**", route => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ detail: "CI fixture: endpoint not mocked" })
  }));
  await page.route("**/ready**", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ status: "ready" })
  }));
  await page.route("**/api/health", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ build_sha: "0123456789abcdef0123456789abcdef01234567", mode: "demo", pilot_commercial_mode: commercialMode })
  }));
  await page.route("**/api/metadata", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ commercial_forecast_configured: false, forecast_mode: "demo" })
  }));
  await page.route("**/api/brand", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ name: "NIEVE", status: "working_name" })
  }));
  await page.route("**/api/pistes*", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify(pistes)
  }));
  await page.route("**/api/predictions/**", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify(prediction)
  }));
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ items: [], total_alert_records: 0, piste_predictions: [] })
  }));
  await page.route("**/api/captures/comparison**", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ status: "insufficient_history", captures: [] })
  }));
  await page.route("**/api/geospatial/pistes*", route => route.fulfill({
    status: 200, contentType: "application/geo+json",
    body: JSON.stringify({ type: "FeatureCollection", retrieved_at: "2026-12-14T08:00:00Z", features: [] })
  }));
  await page.route("**/api/geospatial/satellite/catalogue*", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ sentinel1_grd: { count: 0, items: [] }, sentinel2_l2a: { count: 0, items: [] } })
  }));
}

async function capture(page, testInfo, slug, phase) {
  const dir = "artifacts/s9j/" + testInfo.project.name;
  await fs.mkdir(dir, { recursive: true });
  const screenshotPath = dir + "/" + slug + "-" + phase + ".png";
  try {
    await page.screenshot({ path: screenshotPath, fullPage: true, animations: "disabled" });
  } catch (error) {
    // Full-page capture can exceed Chromium's compositor limits on long pages.
    // Preserve evidence with a viewport capture instead of failing an otherwise valid E2E assertion.
    console.warn("full_page_screenshot_failed_viewport_fallback", String(error));
    await page.screenshot({ path: screenshotPath, fullPage: false, animations: "disabled" });
  }
}

test("S9j: ¿qué reviso hoy? visible en menos de 60 segundos", async ({ page }, testInfo) => {
  const started = Date.now();
  await setupApp(page);
  await page.goto("/?mode=demo");
  await capture(page, testInfo, "what-to-review-today", "before");
  await expect(page.locator("#today")).toBeVisible();
  await expect(page.locator("#today-summary")).not.toContainText("Esperando el primer resumen");
  expect(Date.now() - started).toBeLessThan(60000);
  await capture(page, testInfo, "what-to-review-today", "after");
});

test("S9j: ¿por qué esta pista? muestra factores y procedencia", async ({ page }, testInfo) => {
  await setupApp(page);
  await page.goto("/?mode=demo");
  await expect(page.locator("#name")).toContainText("Pista de prueba 1");
  await page.locator(".why-panel summary").click();
  await capture(page, testInfo, "why-this-piste", "before");
  await expect(page.locator("#why-factors")).toContainText("Lluvia prevista");
  await expect(page.locator("#why-factors")).toContainText("3.2 mm");
  await expect(page.locator("#why-factors")).toContainText("CI_FIXTURE_ONLY");
  await expect(page.locator("#why-factors")).toContainText("cota individual de la pista no está verificada");
  await capture(page, testInfo, "why-this-piste", "after");
});

test("S9j: estado sin conexión no simula una actualización", async ({ page }, testInfo) => {
  await setupApp(page);
  await page.goto("/?mode=demo");
  await expect(page.locator("#name")).toContainText("Pista de prueba 1");
  await capture(page, testInfo, "offline", "before");
  await page.route("**/api/predictions/**", route => route.abort());
  await page.locator("#refresh").click();
  await expect(page.locator("#connection-label")).toContainText("Sin respuesta API");
  await expect(page.locator("#prediction")).toContainText("No se pudo obtener la predicción");
  await capture(page, testInfo, "offline", "after");
});

test("S9j: sin geometría y estado inicial sintético no muestra absolutos", async ({ page }, testInfo) => {
  await setupApp(page);
  await page.goto("/?mode=demo");
  await capture(page, testInfo, "synthetic-no-geometry", "before");
  await expect(page.locator("#prediction")).toContainText("Sin observaciones que fijen el manto de partida");
  await expect(page.locator("#prediction")).not.toContainText("SWE · dispersión P10–P90");
  await expect(page.locator("#prediction")).not.toContainText("Espesor · dispersión P10–P90");
  await expect(page.locator("#prediction")).toContainText("GPS no disponible");
  await capture(page, testInfo, "synthetic-no-geometry", "after");
});

test("S9j: sector de 22 pistas utilizable en móvil sin desbordamiento horizontal", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name.endsWith("-tablet") || testInfo.project.name.endsWith("-desktop"),
    "El requisito de 22 pistas se ejecuta en el proyecto mobile; otros proyectos cubren la misma UI general.");
  await setupApp(page, 22);
  await page.goto("/?mode=demo");
  await capture(page, testInfo, "sector-22-mobile", "before");
  await expect(page.locator("#piste-map .schematic-node")).toHaveCount(22);
  await expect(page.locator("#pistes .piste")).toHaveCount(22);
  const dimensions = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    offenders: Array.from(document.querySelectorAll("body *")).map(el => {
      const rect = el.getBoundingClientRect();
      const ancestors = [];
      for (let parent = el.parentElement; parent && ancestors.length < 6; parent = parent.parentElement) {
        const box = parent.getBoundingClientRect();
        const style = getComputedStyle(parent);
        ancestors.push({ tag: parent.tagName, id: parent.id, className: typeof parent.className === "string" ? parent.className : "",
          left: Math.round(box.left), right: Math.round(box.right), width: Math.round(box.width),
          display: style.display, position: style.position, minWidth: style.minWidth, widthStyle: style.width,
          overflowX: style.overflowX, gridColumns: style.gridTemplateColumns });
      }
      const style = getComputedStyle(el);
      return { tag: el.tagName, id: el.id, className: typeof el.className === "string" ? el.className : "",
        left: Math.round(rect.left), right: Math.round(rect.right), width: Math.round(rect.width),
        scrollWidth: el.scrollWidth, clientWidth: el.clientWidth, display: style.display,
        position: style.position, widthStyle: style.width, maxWidth: style.maxWidth, ancestors };
    }).filter(item => item.right > window.innerWidth + 1 || item.left < -1)
      .sort((a, b) => b.right - a.right).slice(0, 12)
  }));
  expect(dimensions.document, JSON.stringify(dimensions.offenders)).toBeLessThanOrEqual(dimensions.viewport);
  await capture(page, testInfo, "sector-22-mobile", "after");
});

test("S9j: axe no detecta violaciones WCAG graves o críticas en el visor", async ({ page }, testInfo) => {
  await setupApp(page);
  await page.goto("/?mode=demo");
  await expect(page.locator("#today")).toBeVisible();
  await page.addScriptTag({ path: require.resolve("axe-core") });
  const result = await page.evaluate(async () => window.axe.run(document, {
    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] }
  }));
  const severe = result.violations.filter(item => ["serious", "critical"].includes(item.impact));
  expect(severe, JSON.stringify(severe.map(item => ({ id: item.id, impact: item.impact, nodes: item.nodes.length }))))
    .toEqual([]);
  await capture(page, testInfo, "axe-audit", "after");
});

test("S9j D5: Formigal inventory is explicit and Panticosa weather adapter is configured but not live-verified in this view", async ({ page }, testInfo) => {
  await setupApp(page, 1);
  await page.route(url => url.pathname === "/api/pistes" && url.searchParams.get("resort") === "formigal", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify([
      { id: "for-001", resort: "formigal", sector: "Anayet", name: "Formigal fixture", difficulty: "blue", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" }
    ])
  }));
  await page.route(url => url.pathname === "/api/pistes" && url.searchParams.get("resort") === "panticosa", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify([
      { id: "pan-001", resort: "panticosa", sector: "Petrosos", name: "Panticosa fixture", difficulty: "red", geometry_status: "not_available", elevation_status: "unverified_proxy", length_status: "not_available" }
    ])
  }));
  await page.goto("/?mode=demo");
  await capture(page, testInfo, "coverage-panel", "before");
  await expect(page.locator("#resort option")).toHaveCount(2);
  await expect(page.locator('#resort option[value="formigal"]')).toHaveCount(1);
  await expect(page.locator('#resort option[value="panticosa"]')).toHaveCount(1);
  await expect(page.locator("#resort")).toHaveValue("formigal");
  await expect(page.locator("#coverage-status")).toContainText("Inventario declarado: 2 pistas (1 Formigal; 1 Panticosa) en 2 sectores.");
  await expect(page.locator("#coverage-gaps")).toContainText("Panticosa está incluida en el inventario declarado (1 pista); API meteorológica configurada, disponibilidad en vivo no verificada en esta vista.");
  await expect(page.locator("#coverage-gaps")).toContainText("Inventario oficial completo y vigente: no cotejado");
  await capture(page, testInfo, "coverage-panel", "after");
});

test("T2: muestra el SHA real de build cuando health lo proporciona", async ({ page }) => {
  await setupApp(page, 1);
  await page.goto("/?mode=demo");
  await expect(page.locator("#build-sha")).toHaveText("Build SHA: 0123456789ab");
});

test("T5: el piloto comercial excluye Open-Meteo y bloquea el motor horario heredado", async ({ page }) => {
  await setupApp(page, 1, true);
  await page.goto("/?mode=public");
  await expect(page.locator("#source")).toHaveValue("demo");
  await expect(page.locator("#source")).toBeDisabled();
  await expect(page.locator("#refresh")).toBeDisabled();
  await expect(page.locator('#source option[value="public"]')).toHaveAttribute("disabled", "");
  await expect(page.locator('#source option[value="open_meteo"]')).toHaveAttribute("disabled", "");
  await expect(page.locator('#source option[value="open_meteo"]')).toContainText("excluido del piloto comercial");
  await expect(page.locator("#commercial-mode-notice")).toBeVisible();
  await expect(page.locator("#prediction")).toContainText("No se muestran predicciones sintéticas ni Open-Meteo");
});

test("T5: una clave Open-Meteo no reabre el proveedor en modo comercial", async ({ page }) => {
  await setupApp(page, 1, true);
  await page.unroute("**/api/metadata");
  await page.route("**/api/metadata", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ commercial_forecast_configured: true, forecast_mode: "open_meteo" })
  }));
  await page.goto("/?mode=open_meteo");
  await expect(page.locator("#source")).toHaveValue("demo");
  await expect(page.locator('#source option[value="open_meteo"]')).toBeDisabled();
  await expect(page.locator('#source option[value="open_meteo"]')).toContainText("excluido del piloto comercial");
});


test("T5: refresh se habilita solo cuando health confirma modo no comercial", async ({ page }) => {
  await setupApp(page, 1, false);
  await page.goto("/?mode=demo");
  await expect(page.locator("#refresh")).toBeEnabled();
});
