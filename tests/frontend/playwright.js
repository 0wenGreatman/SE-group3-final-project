import { createRequire } from "node:module";

// Use the same locked Playwright installation as the frontend npm script.
const requireFrontend = createRequire(new URL("../../code/frontend/package.json", import.meta.url));
export const { chromium, defineConfig, expect, test } = requireFrontend("@playwright/test");
