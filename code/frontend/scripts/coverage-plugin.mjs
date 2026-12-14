import { readdirSync } from "node:fs";
import { resolve } from "node:path";
import { normalizePath } from "vite";
import istanbul from "vite-plugin-istanbul";
import instrument from "istanbul-lib-instrument";

const { readInitialCoverage } = instrument;

export function browserCoveragePlugin() {
  const source = resolve("src");
  const expected = readdirSync(source, { recursive: true })
    .filter((name) => name.endsWith(".jsx") || name === "useRequestScope.js")
    .map((name) => normalizePath(resolve(source, name)));
  const inventory = new Map();
  const plugin = istanbul({
    include: ["src/**/*.jsx", "src/useRequestScope.js"],
    forceBuildInstrument: true,
  });
  const transform = plugin.transform;
  return {
    ...plugin,
    apply: "build",
    async buildStart() {
      inventory.clear();
      // Transform even files outside the application's import graph for the zero-count baseline.
      await Promise.all(expected.map((id) => this.load({ id })));
    },
    transform(code, id, options) {
      const output = transform.call(this, code, id, options);
      if (output) {
        const { path, hash, coverageData } = readInitialCoverage(output.code);
        inventory.set(path, { hash, coverageData });
      }
      return output;
    },
    generateBundle() {
      const missing = expected.filter((path) => !inventory.has(path));
      if (missing.length) this.error(`Missing browser instrumentation for ${missing.join(", ")}`);
      this.emitFile({
        type: "asset",
        fileName: "coverage-inventory.json",
        source: JSON.stringify(Object.fromEntries(inventory)),
      });
    },
  };
}
