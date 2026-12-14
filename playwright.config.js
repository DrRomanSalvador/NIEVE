const { defineConfig } = require("@playwright/test");

const engines = ["chromium", "firefox", "webkit"];
const viewports = [
  { name: "mobile", viewport: { width: 390, height: 844 } },
  { name: "tablet", viewport: { width: 768, height: 1024 } },
  { name: "desktop", viewport: { width: 1280, height: 800 } }
];

module.exports = defineConfig({
  testDir: "./frontend/e2e",
  timeout: 45000,
  expect: { timeout: 12000 },
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  projects: engines.flatMap(browserName => viewports.map(profile => ({
    name: browserName + "-" + profile.name,
    use: {
      browserName,
      baseURL: "http://127.0.0.1:8000",
      viewport: profile.viewport,
      headless: true,
      screenshot: "only-on-failure",
      trace: "retain-on-failure"
    }
  }))),
  outputDir: "test-results"
});
