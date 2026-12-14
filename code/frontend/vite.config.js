import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(async ({ mode }) => ({
  plugins: [
    react(),
    mode === "coverage" && (await import("./scripts/coverage-plugin.mjs")).browserCoveragePlugin(),
  ],
  build: mode === "coverage" ? { outDir: "dist-coverage", sourcemap: true } : undefined,
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  preview: { proxy: { "/api": "http://127.0.0.1:8000" } },
}));
