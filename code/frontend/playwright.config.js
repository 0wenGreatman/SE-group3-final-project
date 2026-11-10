import { defineConfig } from "@playwright/test";

// A dedicated local frontend and mocked /api prevent browser regressions from
// touching development/production databases, SMTP, or the user's browser.
export default defineConfig({
  testDir: "./tests/browser",
  fullyParallel: true,
  workers: 2,
  timeout: 30000,
  expect: { timeout: 5000 },
  outputDir: "../../output/playwright/profile-polls",
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5184",
    browserName: "chromium",
    headless: true,
    viewport: { width: 1440, height: 1000 },
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev -- --port 5184 --strictPort",
    url: "http://127.0.0.1:5184",
    reuseExistingServer: false,
  },
});
