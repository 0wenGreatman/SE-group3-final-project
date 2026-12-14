import { createRequire } from "node:module";
import { collectBrowserCoverage } from "./browser-coverage-fixture.js";

// Use the same locked Playwright installation as the frontend npm script.
const requireFrontend = createRequire(new URL("../../code/frontend/package.json", import.meta.url));
const playwright = requireFrontend("@playwright/test");
export const { chromium, defineConfig, expect } = playwright;
export const test = process.env.JOINPAL_BROWSER_COVERAGE
  ? collectBrowserCoverage(playwright.test, process.env.JOINPAL_BROWSER_COVERAGE)
  : playwright.test;
