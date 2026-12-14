import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { collectBrowserCoverage } from "./browser-coverage-fixture.js";

test("browser coverage flushes tabs before individual and context close", async (t) => {
  const directory = await mkdtemp(join(tmpdir(), "joinpal-coverage-"));
  t.after(() => rm(directory, { recursive: true }));
  const actions = [];
  const openPages = new Set();
  let addPage;
  const context = {
    async exposeBinding() {},
    async addInitScript() {},
    on(event, callback) {
      assert.equal(event, "page");
      addPage = callback;
    },
    pages: () => [...openPages],
    async close() { actions.push("close context"); },
  };
  function makePage(name) {
    const page = {
      async evaluate() { actions.push(`flush ${name}`); },
      async close() {
        actions.push(`close ${name}`);
        openPages.delete(page);
      },
    };
    openPages.add(page);
    addPage(page);
    return page;
  }
  const browser = { newContext: async () => context };
  const base = { extend: ({ browser }) => browser[0] };
  const collect = collectBrowserCoverage(base, directory);
  await collect({ browser }, async () => {
    const covered = await browser.newContext();
    makePage("first");
    const second = makePage("second");
    await second.close();
    await covered.close();
  });
  assert.deepEqual(actions, ["flush second", "close second", "flush first", "close context"]);
});
