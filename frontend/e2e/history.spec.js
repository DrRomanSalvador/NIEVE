const { test, expect } = require("@playwright/test");

test("history panel exposes independent resort exports on desktop and mobile", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("link", { name: "Historial", exact: true });
  await expect(nav).toBeVisible();
  await nav.click();

  await expect(page.getByRole("heading", { name: "Historial de predicciones" })).toBeVisible();

  for (const resort of ["formigal", "panticosa"]) {
    await expect(page.locator(`a[href="/api/history?resort=${resort}"]`)).toBeVisible();
    const form = page.locator("form.history-filter").filter({
      has: page.locator(`input[name="resort"][value="${resort}"]`)
    });
    await expect(form).toHaveCount(1);
    await expect(form.locator('input[name="from"]')).toBeVisible();
    await expect(form.locator('input[name="to"]')).toBeVisible();
    await expect(form.locator('button[type="submit"]')).toHaveCount(2);
    await expect(form.locator('button[formaction="/api/history/export.pdf"]')).toBeVisible();
  }
});
