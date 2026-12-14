import { fileURLToPath } from "node:url";
import { defineConfig } from "./playwright.js";

const python = process.env.JOINPAL_ACCEPTANCE_PYTHON;
const database = new URL(process.env.DATABASE_URL || "http://invalid");
if (!python || database.protocol !== "mysql+pymysql:" || database.hostname !== "127.0.0.1" ||
    database.port !== "13307" || database.pathname !== "/joinpal") {
  throw new Error("Start the isolated stack through tests/run_local.py --acceptance.");
}

const port = Number(process.env.JOINPAL_ACCEPTANCE_PORT || "5185");
if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error("Invalid loopback port for Playwright acceptance.");
}
const baseURL = `http://127.0.0.1:${port}`;
const instrumented = Boolean(process.env.JOINPAL_BROWSER_COVERAGE);
const acceptanceDir = fileURLToPath(new URL("./acceptance", import.meta.url));
const app = instrumented
  ? `--app-dir "${acceptanceDir}" instrumented_app:make_app --factory`
  : "app.main:app";
const channel = process.env.JOINPAL_ACCEPTANCE_CHANNEL;
if (channel && !["chrome", "msedge"].includes(channel)) {
  throw new Error("Unsupported acceptance browser channel.");
}
export default defineConfig({
  testDir: "./acceptance",
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 8_000 },
  outputDir: process.env.JOINPAL_ACCEPTANCE_ARTIFACTS || "../../output/playwright/acceptance",
  reporter: [["list", { printSteps: true }]],
  use: { baseURL, browserName: "chromium", channel, headless: true, trace: "on" },
  webServer: {
    command: `"${python}" -m uvicorn ${app} --host 127.0.0.1 --port ${port}`,
    cwd: fileURLToPath(new URL("../../code/backend/", import.meta.url)),
    url: `${baseURL}/api/health`,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
