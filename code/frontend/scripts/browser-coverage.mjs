import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { basename, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import coverage from "istanbul-lib-coverage";
import instrument from "istanbul-lib-instrument";
import report from "istanbul-lib-report";
import sourceMaps from "istanbul-lib-source-maps";
import reports from "istanbul-reports";

const { createCoverageMap } = coverage;
const { createInstrumenter } = instrument;
const { createContext } = report;
const { createSourceMapStore } = sourceMaps;

const frontend = fileURLToPath(new URL("../", import.meta.url));
const source = resolve(frontend, "src");
const [rawDirectory, reportDirectory] = process.argv.slice(2).map((path) => resolve(path));
if (!rawDirectory || !reportDirectory) {
  throw new Error("Usage: node scripts/browser-coverage.mjs <raw-directory> <report-directory>");
}

const documents = readdirSync(rawDirectory, { recursive: true }).filter((file) => file.endsWith(".json"));
if (documents.length === 0) throw new Error("No instrumented browser documents were collected");

const raw = createCoverageMap();
for (const document of documents) {
  raw.merge(JSON.parse(readFileSync(join(rawDirectory, document), "utf8")));
}

const mapped = await createSourceMapStore().transformCoverage(raw);
const expected = new Set(readdirSync(source, { recursive: true })
  .filter((name) => name.endsWith(".jsx") || name === "useRequestScope.js")
  .map((name) => join(source, name)));
const normalized = createCoverageMap();
for (const path of mapped.files()) {
  const absolute = isAbsolute(path) ? resolve(path) : resolve(frontend, path);
  if (!expected.has(absolute) || !existsSync(absolute)) {
    throw new Error(`Coverage mapped outside the source inventory: ${path}`);
  }
  const file = mapped.fileCoverageFor(path).toJSON();
  normalized.addFileCoverage({ ...file, path: relative(frontend, absolute).split(sep).join("/") });
  expected.delete(absolute);
}

const instrumenter = createInstrumenter({ esModules: true, parserPlugins: ["jsx"] });
for (const path of expected) {
  const name = relative(frontend, path).split(sep).join("/");
  instrumenter.instrumentSync(readFileSync(path, "utf8"), name);
  const file = instrumenter.lastFileCoverage();
  // Some source modules contain only declarations. Keep those in the inventory.
  normalized.addFileCoverage(file);
}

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
  rawFiles: raw.files().map((path) => basename(path)),
  reportedFiles: normalized.files().sort(),
  includedAsZero: [...expected].map((path) => relative(frontend, path)),
}, null, 2));
