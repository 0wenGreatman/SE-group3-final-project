import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

async function flushPage(page) {
  try {
    await page.evaluate(() => window.__joinPalFlushCoverage?.());
  } catch (error) {
    if (!page.isClosed() && !error.message.includes("Execution context was destroyed")) throw error;
  }
}

async function collectContextCoverage(context, directory) {
  await context.exposeBinding("__joinPalSaveCoverage", ({ page, frame }, id, coverage) => {
    if (frame === page.mainFrame() && /^[0-9a-f-]{36}$/.test(id)) {
      // The explicit close and pagehide snapshots may both report this document.
      writeFileSync(join(directory, `${id}.json`), JSON.stringify(coverage));
    }
  });
  await context.addInitScript(() => {
    if (window !== window.top || !window.isSecureContext) return;
    const id = crypto.randomUUID();
    const prefix = "__joinPalDocumentCoverage:";
    const save = (document, coverage) => window.__joinPalSaveCoverage(document, coverage);
    window.__joinPalFlushCoverage = () => {
      if (window.__coverage__) return save(id, window.__coverage__);
    };

    // Navigation may interrupt a binding call. Queue each document until the binding confirms the write.
    try {
      for (const key of Object.keys(sessionStorage).filter((name) => name.startsWith(prefix))) {
        const coverage = JSON.parse(sessionStorage.getItem(key));
        void save(key.slice(prefix.length), coverage).then(() => sessionStorage.removeItem(key)).catch(() => {});
      }
    } catch {
      // Blank and sandboxed documents can deny storage access.
    }
    window.addEventListener("pagehide", () => {
      if (!window.__coverage__) return;
      const key = prefix + id;
      try {
        sessionStorage.setItem(key, JSON.stringify(window.__coverage__));
      } catch {
        // Still attempt to deliver immediately if storage is unavailable.
      }
      void save(id, window.__coverage__).then(() => sessionStorage.removeItem(key)).catch(() => {});
    });
  });

  context.on("page", (page) => {
    const close = page.close.bind(page);
    page.close = (options) => flushPage(page).finally(() => close(options));
  });
  const close = context.close.bind(context);
  context.close = (options) => Promise.all(context.pages().map(flushPage)).finally(() => close(options));
}

export function collectBrowserCoverage(base, directory) {
  return base.extend({
    browser: [async ({ browser }, use) => {
      mkdirSync(directory, { recursive: true });
      const newContext = browser.newContext;
      browser.newContext = async (...args) => {
        const context = await newContext.apply(browser, args);
        try {
          await collectContextCoverage(context, directory);
        } catch (error) {
          await context.close();
          throw error;
        }
        return context;
      };
      try {
        await use(browser);
      } finally {
        browser.newContext = newContext;
      }
    }, { scope: "worker" }],
  });
}
