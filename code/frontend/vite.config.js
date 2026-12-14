import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(async ({ mode }) => ({
  plugins: [
    react(),
    mode === "coverage" && (await import("vite-plugin-istanbul")).default({
      include: ["src/**/*.jsx", "src/useRequestScope.js"],
      forceBuildInstrument: true,
    }),
  ],
  build: mode === "coverage" ? { sourcemap: true } : undefined,
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  preview: { proxy: { "/api": "http://127.0.0.1:8000" } },
}));
