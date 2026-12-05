import { fileURLToPath } from "node:url";
import { defineConfig } from "./playwright.js";

const python = process.env.JOINPAL_ACCEPTANCE_PYTHON;
const database = new URL(process.env.DATABASE_URL || "http://invalid");
if (!python || database.protocol !== "mysql+pymysql:" || database.hostname !== "127.0.0.1" ||
    database.port !== "13307" || database.pathname !== "/joinpal") {
  throw new Error("Start the isolated stack through tests/run_local.py --acceptance.");
}

const baseURL = "http://127.0.0.1:5185";
export default defineConfig({
  testDir: "./acceptance",
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 8_000 },
  outputDir: process.env.JOINPAL_ACCEPTANCE_ARTIFACTS || "../../output/playwright/acceptance",
  reporter: [["list", { printSteps: true }]],
  use: { baseURL, browserName: "chromium", headless: true, trace: "on" },
  webServer: {
    command: `"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 5185`,
    cwd: fileURLToPath(new URL("../../code/backend/", import.meta.url)),
    url: `${baseURL}/api/health`,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
