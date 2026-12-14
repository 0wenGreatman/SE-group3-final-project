import { mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { basename, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import coverage from "istanbul-lib-coverage";
import report from "istanbul-lib-report";
import sourceMaps from "istanbul-lib-source-maps";
import reports from "istanbul-reports";

const { createCoverageMap } = coverage;
const { createContext } = report;
const { createSourceMapStore } = sourceMaps;

const frontend = fileURLToPath(new URL("../", import.meta.url));
const [rawDirectory, reportDirectory] = process.argv.slice(2).map((path) => resolve(path));
if (!rawDirectory || !reportDirectory) {
  throw new Error("Usage: node scripts/browser-coverage.mjs <raw-directory> <report-directory>");
}

const documents = readdirSync(rawDirectory, { recursive: true }).filter((file) => file.endsWith(".json"));
if (documents.length === 0) throw new Error("No instrumented browser documents were collected");

const inventory = JSON.parse(readFileSync(join(frontend, "dist-coverage", "coverage-inventory.json"), "utf8"));
const normalizedPaths = new Set(Object.keys(inventory).map((name) => resolve(name)));
const raw = createCoverageMap(Object.fromEntries(Object.entries(inventory)
  .map(([path, { coverageData }]) => [path, coverageData])));
const measured = new Set();
const documentIds = new Set();
for (const document of documents) {
  const id = basename(document);
  if (documentIds.has(id)) throw new Error(`Coverage document appears twice: ${id}`);
  documentIds.add(id);
  const data = JSON.parse(readFileSync(join(rawDirectory, document), "utf8"));
  for (const [path, file] of Object.entries(data)) {
    if (!Object.hasOwn(inventory, path) || file.path !== path || file.hash !== inventory[path].hash) {
      throw new Error(`Coverage does not match the current instrumented build: ${path}`);
    }
    measured.add(path);
  }
  raw.merge(data);
}
if (measured.size === 0) throw new Error("No instrumented browser documents were collected");

const mapped = await createSourceMapStore().transformCoverage(raw);
const normalized = createCoverageMap();
for (const path of mapped.files()) {
  const absolute = isAbsolute(path) ? resolve(path) : resolve(frontend, path);
  if (!normalizedPaths.has(absolute)) {
    throw new Error(`Coverage mapped outside the source inventory: ${path}`);
  }
  const file = mapped.fileCoverageFor(path).toJSON();
  normalized.addFileCoverage({ ...file, path: relative(frontend, absolute).split(sep).join("/") });
}
if (normalized.files().length !== normalizedPaths.size) throw new Error("Mapped coverage is missing source files");

mkdirSync(reportDirectory, { recursive: true });
const context = createContext({
  dir: reportDirectory,
  coverageMap: normalized,
  sourceFinder: (path) => readFileSync(resolve(frontend, path), "utf8"),
});
for (const format of ["text", "json", "json-summary", "html"]) {
  reports.create(format).execute(context);
}
writeFileSync(join(reportDirectory, "inventory.json"), JSON.stringify({
  documents: documents.length,
  rawFiles: [...measured].map((path) => basename(path)),
  reportedFiles: normalized.files().sort(),
  includedAsZero: Object.keys(inventory).filter((path) => !measured.has(path)).map((path) => relative(frontend, path)),
}, null, 2));
