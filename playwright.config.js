const { defineConfig } = require("@playwright/test");

const engines = ["chromium", "firefox", "webkit"];
const viewports = [
  { name: "mobile", width: 390, height: 844 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1440, height: 900 }
];

module.exports = defineConfig({
  testDir: "./frontend/e2e",
  timeout: 60000,
  expect: { timeout: 15000 },
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  fullyParallel: true,
  projects: engines.flatMap(browserName => viewports.map(viewport => ({
    name: browserName + "-" + viewport.name,
    use: {
      baseURL: "http://127.0.0.1:8000",
      browserName,
      viewport: { width: viewport.width, height: viewport.height },
      headless: true,
      screenshot: "only-on-failure",
      trace: "retain-on-failure"
    }
  }))),
  outputDir: "test-results"
});
