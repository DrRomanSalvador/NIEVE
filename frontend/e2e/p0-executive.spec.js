const { test, expect } = require("@playwright/test");

test("P0: escenarios editables, registro de decisión y exportación local", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.removeItem("nieve-p0-decision-ledger-v1");
    localStorage.removeItem("nieve-p0-scenarios-v1");
  });
  await page.route("**/api/**", route => route.fulfill({
    status:503,contentType:"application/json",body:JSON.stringify({detail:"fixture unavailable"})
  }));
  const json = body => ({status:200,contentType:"application/json",body:JSON.stringify(body)});
  await page.route("**/api/brand", route => route.fulfill(json({name:"NIEVE"})));
  await page.route("**/api/health", route => route.fulfill(json({build_sha:"0123456789abcdef0123456789abcdef01234567",pilot_commercial_mode:false,mode:"demo"})));
  await page.route("**/api/metadata", route => route.fulfill(json({forecast_mode:"demo",commercial_forecast_configured:false})));
  await page.route("**/api/pistes?**", route => route.fulfill(json([{
    id:"for-001",resort:"formigal",sector:"Anayet",name:"Pista fixture",difficulty:"blue",
    geometry_status:"not_available",elevation_status:"unverified_proxy",length_status:"not_available"
  }])));
  await page.route("**/api/pistes", route => route.fulfill(json([{
    id:"for-001",resort:"formigal",sector:"Anayet",name:"Pista fixture",difficulty:"blue",
    geometry_status:"not_available",elevation_status:"unverified_proxy",length_status:"not_available"
  }])));
  await page.route("**/api/alerts**", route => route.fulfill(json({items:[],total_alert_records:0,piste_predictions:[]})));
  await page.route("**/api/captures/comparison**", route => route.fulfill(json({status:"insufficient_history"})));
  await page.route("**/api/ingestion/status", route => route.fulfill(json({scheduler_enabled:false,sources:{}})));
  await page.route("**/api/predictions/**", route => route.fulfill(json({
    mode:"demo",model_version:"0.6.1",weather_provenance:{source:"synthetic_demo",synthetic:true,snapshot_id:"snapshot-p0-fixture",snapshot_sha256:"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",capture_id:"capture-p0-fixture"},
    initial_state:{kind:"synthetic"},snow_observation:null,result:{horizons:{}}
  })));
  await page.route("**/ready", route => route.fulfill(json({status:"ready"})));
  await page.goto("/?mode=demo");
  const panel = page.locator("#p0-executive");
  await expect(panel).toBeVisible();
  await expect(page.locator("#geo-map iframe")).toHaveAttribute("title", /OpenSnowMap/);
  await expect(page.locator("#geo-source-status")).toContainText("ODbL");

  await panel.locator('input[name="name"]').fill("Lluvia hipotética");
  await panel.locator('input[name="rain"]').fill("12");
  await panel.locator('input[name="cost"]').fill("1200");
  await panel.locator('input[name="exposure"]').fill("5000");
  await panel.locator("#p0-scenario-form button[type=submit]").click();
  await expect(panel.locator("#p0-scenarios")).toContainText("3800");
  await expect(page.locator("#snapshot-meta")).toContainText("snapshot-p0-fixture");
  await expect(panel.locator("#p0-scenarios")).toContainText("-1.7 °C · MODELADO");

  await panel.locator('input[name="subject"]').fill("Revisar escenario de lluvia");
  await panel.locator('input[name="actor"]').fill("Usuario de prueba");
  await panel.locator('input[name="owner"]').fill("Dirección de prueba");
  await panel.locator('input[name="review"]').fill("2026-12-20");
  await panel.locator('textarea[name="choice"]').fill("Pendiente de decisión humana");
  await panel.locator('textarea[name="evidence"]').fill("Entradas hipotéticas del usuario; sin observación real.");
  await panel.locator("#p0-decision-form button[type=submit]").click();
  await expect(panel.locator("#p0-decisions")).toContainText("Revisar escenario de lluvia");
  await expect(panel.locator("#p0-decisions")).toContainText("Dirección de prueba");
  await expect(panel.locator("#p0-decisions")).toContainText("Usuario de prueba");
  await expect(panel.locator("#p0-decisions")).toContainText("snapshot-p0-fixture");
  await expect(panel.locator("#p0-decisions")).toContainText("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
  await expect(panel).toContainText("Diccionario de KPI disponibles");
  await expect(panel.locator("#p0-decisions code").last()).toHaveText(/^[0-9a-f]{64}$/);

  const downloadPromise = page.waitForEvent("download");
  await panel.locator("#p0-export-json").click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("nieve-p0-decision-ledger.json");
  await expect(panel.locator("#p0-source-status")).toContainText("Health / build");
  await expect(panel.locator("#p0-source-status")).toContainText("Readiness / persistencia");
});
