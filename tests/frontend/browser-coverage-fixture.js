import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export function collectBrowserCoverage(base, directory) {
  return base.extend({
    browser: [async ({ browser }, use) => {
      mkdirSync(directory, { recursive: true });
      const newContext = browser.newContext;
      browser.newContext = async (...args) => {
        const context = await newContext.apply(browser, args);
        await context.exposeBinding("__joinPalSaveCoverage", ({ page, frame }, id, coverage) => {
          if (frame === page.mainFrame() && /^[0-9a-f-]{36}$/.test(id)) {
            // The close snapshot and pagehide can report the same document.
            writeFileSync(join(directory, `${id}.json`), JSON.stringify(coverage));
          }
        });
        await context.addInitScript(() => {
          if (window !== window.top || !window.isSecureContext) return;
          const id = crypto.randomUUID();
          const key = "__joinPalPreviousDocumentCoverage";
          window.__joinPalFlushCoverage = () => {
            if (window.__coverage__) return window.__joinPalSaveCoverage(id, window.__coverage__);
          };
          // A binding call can be interrupted when Chromium unloads the document.
          // Keep a copy for the next document on this origin to deliver.
          let previous;
          try {
            previous = sessionStorage.getItem(key);
          } catch {
            // Blank and sandboxed documents can deny storage access.
          }
          if (previous) {
            void window.__joinPalSaveCoverage(...JSON.parse(previous)).then(() => {
              if (sessionStorage.getItem(key) === previous) sessionStorage.removeItem(key);
            });
          }
          window.addEventListener("pagehide", () => {
            if (!window.__coverage__) return;
            try {
              sessionStorage.setItem(key, JSON.stringify([id, window.__coverage__]));
            } catch {
              // Still attempt to deliver immediately if session storage is unavailable.
            }
            void window.__joinPalFlushCoverage();
          });
        });

        const close = context.close.bind(context);
        context.close = async (options) => {
          try {
            await Promise.all(context.pages().map(async (page) => {
              try {
                await page.evaluate(() => window.__joinPalFlushCoverage?.());
              } catch (error) {
                if (!page.isClosed() && !error.message.includes("Execution context was destroyed")) throw error;
              }
            }));
          } finally {
            await close(options);
          }
        };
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
