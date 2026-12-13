const { test, expect } = require("@playwright/test");
const fs = require("node:fs");
const path = require("node:path");

test("visor horizons, scrubber, playback, provenance and API error state", async ({ page }) => {
  await fs.promises.mkdir("artifacts", { recursive: true });
  await page.goto("/");
  await expect(page.locator("#pistes .piste").first()).toBeVisible({ timeout: 30000 });

  // Switch to the explicit synthetic demo mode for deterministic browser checks.
  await page.locator("#source").selectOption("demo");
  await page.locator("#refresh").click();
  await expect(page.locator("#prediction .horizon")).toHaveCount(5, { timeout: 30000 });

  const expected = [
    ["24h", "24 horas"], ["48h", "48 horas"], ["72h", "72 horas"],
    ["7d", "7 días"], ["14d", "14 días"]
  ];
  for (const [value, label] of expected) {
    await page.locator("#horizon").selectOption(value);
    await expect(page.locator("#horizon-label")).toHaveText(label);
  }

  await page.locator("#horizon-scrubber").evaluate(el => { el.value = "2"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  await expect(page.locator("#horizon-label")).toHaveText("72 horas");
  await page.locator("#play-timeline").click();
  await expect(page.locator("#play-timeline")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#horizon-label")).not.toHaveText("72 horas", { timeout: 5000 });
  await page.locator("#play-timeline").click();
  await expect(page.locator("#play-timeline")).toHaveAttribute("aria-pressed", "false");

  await expect(page.locator("#evidence-layers")).toContainText("MODELADO");
  await expect(page.locator("#evidence-layers")).toContainText("SATELITE");
  await expect(page.locator("#evidence-layers")).toContainText("MEDIDA_ESTACION_PUBLICA");
  await expect(page.locator("#evidence-layers")).toContainText("MEDIDA_ESTACION_CLIENTE");
  await expect(page.locator("#snapshot-meta")).toContainText("Procedencia:");
  await expect(page.locator("#snapshot-meta")).toContainText("Hora de referencia del pronóstico:");
  await page.screenshot({ path: "artifacts/visor-provenance.png", fullPage: true });

  // Force a real HTTP 503 response at the alert endpoint and assert the visible error state.
  await page.route("**/api/alerts**", route => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: "CI-only simulated persistence outage" })
  }));
  await page.locator("#refresh").click();
  await expect(page.locator("#connection-label")).toContainText("503", { timeout: 15000 });
  await expect(page.locator("#alerts")).toContainText("HTTP 503");
  await page.screenshot({ path: "artifacts/visor-error-503.png", fullPage: true });
});
