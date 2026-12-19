const { defineConfig } = require("@playwright/test");

const projects = [
  {
    name: "chromium-desktop",
    use: {
      baseURL: "http://127.0.0.1:8000",
      browserName: "chromium",
      viewport: { width: 1440, height: 900 },
      headless: true,
      screenshot: "only-on-failure",
      trace: "retain-on-failure"
    }
  },
  {
    name: "chromium-mobile",
    use: {
      baseURL: "http://127.0.0.1:8000",
      browserName: "chromium",
      viewport: { width: 390, height: 844 },
      isMobile: true,
      hasTouch: true,
      headless: true,
      screenshot: "only-on-failure",
      trace: "retain-on-failure"
    }
  }
];

module.exports = defineConfig({
  testDir: "./frontend/e2e",
  timeout: 60000,
  expect: { timeout: 15000 },
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  fullyParallel: true,
  projects,
  outputDir: "test-results"
});
