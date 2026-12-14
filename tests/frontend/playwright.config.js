import { fileURLToPath } from "node:url";
import { defineConfig } from "./playwright.js";

const hasCoverage = Boolean(process.env.JOINPAL_BROWSER_COVERAGE);

// A dedicated local frontend and mocked /api prevent browser regressions from
// touching development/production databases, SMTP, or the user's browser.
export default defineConfig({
  testDir: "./browser",
  fullyParallel: true,
  workers: 2,
  timeout: 30000,
  expect: { timeout: 5000 },
  outputDir: process.env.JOINPAL_BROWSER_ARTIFACTS || "../../output/playwright/profile-polls",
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
    command: hasCoverage
      ? "npm run preview -- --mode coverage --port 5184 --strictPort"
      : "npm run dev -- --port 5184 --strictPort",
    cwd: fileURLToPath(new URL("../../code/frontend/", import.meta.url)),
    url: "http://127.0.0.1:5184",
    reuseExistingServer: false,
  },
});
