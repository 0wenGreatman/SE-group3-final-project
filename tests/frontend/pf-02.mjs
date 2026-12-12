import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { stdin } from "node:process";
import { setTimeout as delay } from "node:timers/promises";

import { chromium } from "./playwright.js";

const titles = { approval: "報名已核准", offer: "遞補邀請" };
const isId = (value) => typeof value === "string" && /^[\da-f-]{36}$/i.test(value);

function validate(config) {
  const url = new URL(config.origin);
  const { events, pilot, runId, revision, clock } = config;
  if (url.origin !== config.origin ||
      !(url.protocol === "https:" || ((pilot || config.coordinated) && url.protocol === "http:" && url.hostname === "127.0.0.1"))) {
    throw new Error("PF-02 requires the fixed HTTPS revision origin (loopback for the pilot).");
  }
  if (!runId || !revision || !clock || !Array.isArray(events) ||
      events.length !== (pilot ? 2 : 60)) throw new Error("Missing PF-02 metadata or events.");
  for (const action of Object.keys(titles)) {
    if (events.filter((item) => item.action === action).length !== (pilot ? 1 : 30)) {
      throw new Error("PF-02 requires equal approval and offer counts.");
    }
  }
  for (const event of events) {
    if (![event.recipientId, event.eventId, event.registrationId].every(isId) ||
        !event.title || !event.recipientSession || !event.hostSession) {
      throw new Error("Each sample needs a mapped event, host, recipient, and registration.");
    }
  }
  for (const field of ["recipientId", "recipientSession", "title", "registrationId"]) {
    if (new Set(events.map((event) => event[field])).size !== events.length) {
      throw new Error("PF-02 samples must have distinct recipients and notification targets.");
    }
  }
}

function session(origin, token) {
  return { name: "joinpal_session", value: token, url: origin, httpOnly: true,
    secure: origin.startsWith("https:"), sameSite: "Lax" };
}

async function prepare(browser, origin, event, gatewayToken, staticAssets) {
  const context = await browser.newContext({ baseURL: origin });
  let stage = "navigation";
  try {
    await context.addCookies([session(origin, event.recipientSession)]);
    if (gatewayToken) {
      // Authenticate only same-origin requests. Do not forward the IAM token across redirects.
      await context.route("**/*", async (route) => {
        const url = new URL(route.request().url());
        if (url.origin !== origin) {
          await route.abort();
          return;
        }
        try {
          if (url.pathname.startsWith("/assets/") && route.request().method() === "GET") {
            if (!staticAssets.has(url.href)) {
              const download = route.fetch({
                headers: { Authorization: `Bearer ${gatewayToken}` }, maxRedirects: 0,
              }).then(async (response) => {
                if (!response.ok()) throw new Error("Static asset was unavailable.");
                return { contentType: response.headers()["content-type"], body: await response.body() };
              }).catch((error) => {
                staticAssets.delete(url.href);
                throw error;
              });
              staticAssets.set(url.href, download);
            }
            await route.fulfill(await staticAssets.get(url.href));
            return;
          }
          const response = await route.fetch({
            headers: { ...await route.request().allHeaders(), Authorization: `Bearer ${gatewayToken}` },
            maxRedirects: 0,
          });
          await route.fulfill({ response });
        } catch {
          await route.abort();
        }
      });
    }
    const page = await context.newPage();
    const poll = page.waitForResponse(
      (response) => response.url() === origin + "/api/notifications" && response.ok(), { timeout: 45_000 },
    );
    const [, response] = await Promise.all([
      page.goto("/#/notifications", { waitUntil: "domcontentloaded", timeout: 45_000 }),
      poll,
    ]);
    stage = "identity";
    if ((await response.json()).userId !== event.recipientId) throw new Error("Recipient identity mismatch.");
    stage = "notification_page";
    await page.getByRole("heading", { name: "通知中心", exact: true }).waitFor({ timeout: 5_000 });
    const expectedBody = new RegExp("^" + event.title.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "：");
    const note = page.locator("article.notification")
      .filter({ has: page.getByRole("heading", { name: titles[event.action], exact: true }) })
      .filter({ has: page.getByText(expectedBody) });
    stage = "before_state";
    if (await note.count()) throw new Error("Notification already exists before the operation.");
    return { context, page, note };
  } catch {
    await context.close();
    return { setupFailure: stage };
  }
}

async function sample(host, target, origin, event, scheduledAt, windowEnd, output, capture, gatewayToken) {
  const row = { action: event.action, recipientId: event.recipientId, eventId: event.eventId,
    registrationId: event.registrationId, scheduledAt };
  if (target.setupFailure) return { ...row, outcome: "recipient_setup_failed", stage: target.setupFailure };
  await delay(Math.max(0, scheduledAt - Date.now()));
  if (Date.now() >= windowEnd) return { ...row, outcome: "window_missed" };

  const approval = event.action === "approval";
  const path = approval ? `/api/registrations/${event.registrationId}/review`
    : `/api/events/${event.eventId}/offers`;
  const data = approval ? { decision: "APPROVED" } : { registrationId: event.registrationId };
  const displayed = target.note.waitFor({ state: "visible", timeout: 12_000 })
    .then(() => Date.now(), () => null);
  row.requestAt = Date.now();
  let result;
  try {
    const response = await host.post(origin + path, {
      headers: {
        Origin: origin, "X-JoinPal-Request": "1", Cookie: `joinpal_session=${event.hostSession}`,
        ...(gatewayToken ? { Authorization: `Bearer ${gatewayToken}` } : {}),
      },
      data, maxRedirects: 0, timeout: 10_000,
    });
    row.responseAt = Date.now();
    row.http = response.status();
    result = await response.json();
  } catch {
    row.responseAt = Date.now();
  }
  row.visibleAt = await displayed;
  row.upperBoundMs = row.visibleAt === null ? null : row.visibleAt - row.requestAt;
  const applied = approval ? row.http === 200 && result?.status === "APPROVED"
    : row.http === 201 && isId(result?.id);
  if (!applied) row.outcome = "submit_failed";
  else if (row.visibleAt === null) row.outcome = "not_visible";
  else if (row.visibleAt < row.requestAt || row.visibleAt > windowEnd || row.responseAt > windowEnd) {
    row.outcome = "outside_window";
  } else if (row.upperBoundMs > 5000) row.outcome = "over_5s";
  else row.outcome = "within_5s";
  if (capture && row.visibleAt !== null) {
    const screenshot = `${event.action}.png`;
    try {
      await target.note.screenshot({ path: join(output, screenshot), timeout: 3_000 });
      row.screenshot = screenshot;
    } catch {}
  }
  return row;
}

async function run(config, output) {
  validate(config);
  const gatewayToken = config.origin.startsWith("https:") ? process.env.JOINPAL_PF02_ID_TOKEN : undefined;
  await mkdir(output, { recursive: true });
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const operator = await browser.newContext();
  try {
    const targets = [];
    const staticAssets = new Map();
    for (let offset = 0; offset < config.events.length; offset += 5) {
      targets.push(...await Promise.all(
        config.events.slice(offset, offset + 5).map((event) => prepare(browser, config.origin, event, gatewayToken, staticAssets)),
      ));
    }
    if (config.requireAllReady) {
      const initialFailures = targets.flatMap((target, index) => target.setupFailure
        ? [{ index, stage: target.setupFailure }] : []);
      for (let retry = 0; retry < 2; retry++) {
        const missing = targets.flatMap((target, index) => target.setupFailure ? [index] : []);
        if (!missing.length) break;
        for (let offset = 0; offset < missing.length; offset += 3) {
          await Promise.all(missing.slice(offset, offset + 3).map(async (index) => {
            targets[index] = await prepare(browser, config.origin, config.events[index], gatewayToken, staticAssets);
          }));
        }
      }
      const remaining = targets.flatMap((target, index) => target.setupFailure
        ? [{ index, stage: target.setupFailure }] : []);
      await writeFile(join(output, "setup.json"), JSON.stringify({
        requested: targets.length, ready: targets.length - remaining.length, initialFailures, remaining,
      }, null, 2) + "\n", { flag: "wx" });
      if (remaining.length) throw new Error("The comparable round requires all recipients to be ready.");
    }
    const health = await operator.request.get(config.origin + "/api/health", {
      headers: gatewayToken ? { Authorization: `Bearer ${gatewayToken}` } : {},
      maxRedirects: 0,
      timeout: 20_000,
    });
    if (!health.ok() || (await health.json()).database !== "mysql") throw new Error("Operator health check failed.");
    const start = config.pilot ? Date.now() + 500
      : config.coordinated ? Date.now() + 80_000 : Date.parse(config.windowStart);
    const end = config.pilot ? start + 25_000 : config.coordinated ? start + 300_000 : Date.parse(config.windowEnd);
    if (!Number.isFinite(start) || end - start !== (config.pilot ? 25_000 : 300_000)) {
      throw new Error("The official measurement window must match the 300-second PF-01 hold.");
    }
    const preparedAt = Date.now();
    if (config.coordinated) {
      console.log(JSON.stringify({ windowStart: start, windowEnd: end,
        readyContexts: targets.filter((item) => !item.setupFailure).length }));
    }
    const samples = await Promise.all(config.events.map(async (event, index) => {
      const scheduledAt = start + (config.pilot ? index * 3500 : index * 4800);
      if (!config.pilot && preparedAt >= start) {
        return { action: event.action, recipientId: event.recipientId, eventId: event.eventId,
          registrationId: event.registrationId, scheduledAt, outcome: "recipient_setup_missed_window" };
      }
      const capture = config.events.findIndex((item) => item.action === event.action) === index;
      return sample(operator.request, targets[index], config.origin, event, scheduledAt, end, output, capture, gatewayToken);
    }));
    const within = samples.filter((item) => item.outcome === "within_5s").length;
    const measurements = samples.filter((item) => ["within_5s", "over_5s"].includes(item.outcome))
      .map((item) => item.upperBoundMs).sort((a, b) => a - b);
    const passed = within >= (config.pilot ? 2 : 57);
    const report = { runId: config.runId, revision: config.revision, origin: config.origin,
      pilot: config.pilot, browser: browser.version(), clock: config.clock,
      measurement: "client_request_to_visible_dom_upper_bound", preparedAt, windowStart: start, windowEnd: end,
      planned: samples.length, within5Seconds: within, passed,
      visibleDelayMs: measurements, samples };
    await writeFile(join(output, "result.json"), JSON.stringify(report, null, 2) + "\n", { flag: "wx" });
    console.log(`PF-02 ${config.pilot ? "pilot" : "hold"}: ${within}/${samples.length} within 5 seconds.`);
    return passed ? 0 : 1;
  } finally {
    await browser.close();
  }
}

try {
  let input = "";
  for await (const chunk of stdin.setEncoding("utf8")) input += chunk;
  process.exitCode = await run(JSON.parse(input), process.argv[2]);
} catch {
  console.error("PF-02 probe setup or execution failed. Verify the browser, window and sanitized run metadata.");
  process.exitCode = 1;
}
