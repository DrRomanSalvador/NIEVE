const { defineConfig } = require("@playwright/test");

module.exports = defineConfig({
  testDir: "./frontend/e2e",
  timeout: 45000,
  expect: { timeout: 12000 },
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:8000",
    browserName: "chromium",
    headless: true,
    screenshot: "only-on-failure",
    trace: "retain-on-failure"
  },
  outputDir: "test-results"
});
